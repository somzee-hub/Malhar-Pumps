from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.common import is_director

ROLES = [
    ('sales_exec', 'Sales Executive (own enquiries and orders)'),
    ('sales_head', 'Sales Head'),
    ('eng_exec', 'Design Engineer'),
    ('eng_head', 'Engineering Head'),
    ('purchase_exec', 'Purchase and Stores Executive'),
    ('purchase_head', 'Purchase Head'),
    ('prod_exec', 'Production Supervisor'),
    ('prod_head', 'Production Head'),
    ('qc_exec', 'QC Inspector'),
    ('qc_head', 'Quality Head'),
    ('acc_exec', 'Accounts Executive'),
    ('acc_head', 'Accounts Head'),
    ('service_exec', 'Service Engineer (own tickets)'),
    ('service_head', 'Service Head'),
    ('support', 'Support, view only'),
    ('none', 'No Pump Works access'),
]

PREVIEW = {
    'sales_exec': 'Own enquiries, pump selection, quotations and the works orders of own customers. Cannot approve a quotation below the margin floor.',
    'sales_head': 'Every enquiry, quotation and works order. Moves works orders out of Order Accepted. Margin approval still needs a Director.',
    'eng_exec': 'Every works order. Prepares datasheets and drawings and sends them to the customer. Cannot record the customer approval.',
    'eng_head': 'As Design Engineer, plus records customer approvals and moves works orders to Material Planning.',
    'purchase_exec': 'Materials, requests for quotation, receipts and dispatch details. Cannot approve own purchase orders.',
    'purchase_head': 'As Purchase Executive, plus approves purchase orders up to the Director limit.',
    'prod_exec': 'Manufacturing orders and the production checklist. Moves works orders to Performance Testing.',
    'prod_head': 'As Production Supervisor, plus manufacturing settings.',
    'qc_exec': 'Test readings, retests and inspection witness. Moves works orders to QC Released only when every unit passes.',
    'qc_head': 'As QC Inspector, for every works order.',
    'acc_exec': 'Payment milestones, customer receipts and invoices. Sees the money tiles on the cockpit.',
    'acc_head': 'As Accounts Executive, plus Odoo accounting as adviser.',
    'service_exec': 'Installed pumps and own service tickets. Commissioning checklist and site visits.',
    'service_head': 'Every ticket and AMC. Assigns engineers, closes tickets, starts AMCs.',
    'support': 'Reads every Pump Works record. Cannot create, change or delete anything. For IT, auditors or Ochre support.',
    'none': 'Removes every Pump Works role. Other Odoo apps the user has are kept.',
}


def _module_groups(env):
    return env['res.groups'].search([('privilege_id.category_id', '=', env.ref('ochre_malharpumps.module_category_pumpworks').id)]) \
        | env.ref('ochre_malharpumps.group_user')


class AccessWizard(models.TransientModel):
    _name = 'mp.access.wizard'
    _description = 'Give access'

    mode = fields.Selection([('existing', 'Existing user'), ('new', 'New user')], default='existing', required=True)
    user_id = fields.Many2one('res.users', domain="[('share', '=', False), ('id', '>', 2)]")
    name = fields.Char()
    login = fields.Char()
    password = fields.Char('First password')
    role = fields.Selection(ROLES, required=True, default='sales_exec')
    allowed = fields.Boolean('Access allowed', default=True)
    current = fields.Char('Current role', compute='_compute_preview')
    preview = fields.Text(compute='_compute_preview')

    @api.depends('role', 'user_id')
    def _compute_preview(self):
        for w in self:
            w.preview = PREVIEW.get(w.role, '')
            w.current = w.user_id and w.user_id.sudo()._mp_role_label() or ''

    def _check(self):
        if not is_director(self.env):
            raise UserError(self.env._('Only a Director can give access.'))

    def action_apply(self):
        self._check()
        Users = self.env['res.users'].sudo()
        if self.mode == 'new':
            if not (self.name and self.login and self.password):
                raise UserError(self.env._('Enter the name, login and first password.'))
            if Users.with_context(active_test=False).search_count([('login', '=', self.login)]):
                raise UserError(self.env._('Login %s is already in use.', self.login))
            user = Users.with_context(no_reset_password=True).create({
                'name': self.name, 'login': self.login, 'password': self.password,
                'email': '%s@example.com' % self.login, 'notification_type': 'inbox',
                'group_ids': [(6, 0, [self.env.ref('base.group_user').id])],
            })
        else:
            user = self.user_id.sudo()
            if not user:
                raise UserError(self.env._('Choose the user.'))
        director = self.env.ref('ochre_malharpumps.group_director')
        if user.id in (1, 2) or user.login == 'ochre' or director in user.all_group_ids or user.has_group('base.group_system'):
            raise UserError(self.env._('Directors and the Ochre administrator cannot be changed from this screen.'))
        groups = _module_groups(self.env) - director
        cmds = [(3, g.id) for g in groups]
        if self.role != 'none':
            cmds.append((4, self.env.ref('ochre_malharpumps.group_%s' % self.role).id))
        user.write({'group_ids': cmds, 'active': self.allowed})
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'title': self.env._('Access updated'), 'type': 'success', 'sticky': False,
                       'message': self.env._('%(n)s: %(r)s%(b)s', n=user.name, r=dict(ROLES)[self.role], b='' if self.allowed else ', blocked'),
                       'next': {'type': 'ir.actions.act_window_close'}},
        }


class ResUsers(models.Model):
    _inherit = 'res.users'

    mp_role = fields.Char('Pump Works role', compute='_compute_mp_role')

    def _mp_role_label(self):
        self.ensure_one()
        if self.has_group('ochre_malharpumps.group_director'):
            return 'Director'
        labels = []
        for key, label in ROLES:
            if key == 'none':
                continue
            g = self.env.ref('ochre_malharpumps.group_%s' % key, raise_if_not_found=False)
            if g and g in self.group_ids:
                labels.append(label.split(' (')[0])
        return ', '.join(labels)

    def _compute_mp_role(self):
        for u in self:
            u.mp_role = u.sudo()._mp_role_label()

    def action_mp_change_access(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mp.access.wizard', 'view_mode': 'form', 'target': 'new',
                'context': {'default_mode': 'existing', 'default_user_id': self.id}}
