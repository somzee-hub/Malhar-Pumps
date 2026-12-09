from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import is_director, need, param


class MpAsset(models.Model):
    _name = 'mp.asset'
    _description = 'Installed pump or meter'
    _inherit = ['mail.thread']
    _order = 'warranty_end, name'

    name = fields.Char('Serial number', required=True)
    job_id = fields.Many2one('mp.job', string='Works order', index=True)
    unit_id = fields.Many2one('mp.job.unit')
    partner_id = fields.Many2one('res.partner', string='Customer', required=True, index=True)
    model_id = fields.Many2one('mp.pump.model', required=True)
    category = fields.Selection(related='model_id.category', store=True)
    site = fields.Char()
    install_date = fields.Date('Installed on')
    warranty_end = fields.Date('Warranty ends')
    under_warranty = fields.Boolean(compute='_compute_cover')
    warranty_days_left = fields.Integer(compute='_compute_cover')
    amc_id = fields.Many2one('mp.amc', string='AMC', index=True)
    coverage = fields.Selection([('warranty', 'Warranty'), ('amc', 'AMC'), ('none', 'Chargeable')], compute='_compute_cover')
    ticket_ids = fields.One2many('mp.ticket', 'asset_id')
    ticket_count = fields.Integer(compute='_compute_cover')
    active = fields.Boolean(default=True)

    def _compute_cover(self):
        today = fields.Date.context_today(self)
        for a in self:
            a.under_warranty = bool(a.warranty_end and a.warranty_end >= today)
            a.warranty_days_left = (a.warranty_end - today).days if a.under_warranty else 0
            amc_live = a.amc_id and a.amc_id.state == 'running' and a.amc_id.date_end >= today
            a.coverage = 'warranty' if a.under_warranty else ('amc' if amc_live else 'none')
            a.ticket_count = len(a.ticket_ids)

    def action_amc_offer(self):
        need(self.env, 'ochre_malharpumps.group_service_exec', 'raise an AMC offer')
        leads = self.env['crm.lead']
        for partner in self.mapped('partner_id'):
            assets = self.filtered(lambda a: a.partner_id == partner)
            leads |= self.env['crm.lead'].sudo().create({
                'name': 'AMC offer: %d pumps at %s' % (len(assets), partner.name),
                'partner_id': partner.id, 'type': 'opportunity', 'mp_asset_id': assets[:1].id,
                'expected_revenue': 9500 * len(assets),
                'description': 'Warranty ending on: %s' % ', '.join(assets.mapped('name')),
            })
        return {'type': 'ir.actions.act_window', 'res_model': 'crm.lead', 'view_mode': 'list,form',
                'domain': [('id', 'in', leads.ids)], 'name': self.env._('AMC offers')}


class MpTicket(models.Model):
    _name = 'mp.ticket'
    _description = 'Service ticket'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(required=True, copy=False, readonly=True, default='New')
    asset_id = fields.Many2one('mp.asset', string='Pump', required=True, index=True)
    partner_id = fields.Many2one(related='asset_id.partner_id', store=True, string='Customer')
    model_id = fields.Many2one(related='asset_id.model_id', store=True)
    ticket_type = fields.Selection([('breakdown', 'Breakdown'), ('preventive', 'Preventive visit'),
                                    ('warranty', 'Warranty claim'), ('commissioning', 'Commissioning support')],
                                   required=True, default='breakdown')
    priority = fields.Selection([('critical', 'Critical'), ('high', 'High'), ('normal', 'Normal')], default='normal', required=True)
    complaint = fields.Text()
    opened_on = fields.Datetime(default=fields.Datetime.now, required=True)
    deadline = fields.Datetime('Respond by', compute='_compute_deadline', store=True)
    engineer_id = fields.Many2one('res.users', string='Service engineer', index=True, tracking=True)
    state = fields.Selection([('new', 'New'), ('assigned', 'Assigned'), ('in_progress', 'On site'),
                              ('resolved', 'Resolved'), ('closed', 'Closed')], default='new', tracking=True, required=True)
    coverage = fields.Selection([('warranty', 'Warranty'), ('amc', 'AMC'), ('none', 'Chargeable')], readonly=True)
    root_cause = fields.Char()
    resolution = fields.Text()
    resolved_on = fields.Datetime()
    past_sla = fields.Boolean(compute='_compute_sla', search='_search_past_sla')
    hours_open = fields.Integer(compute='_compute_sla')
    amc_id = fields.Many2one('mp.amc', index=True)
    spares_order_id = fields.Many2one('sale.order', string='Spares quotation', readonly=True)

    @api.depends('opened_on', 'priority')
    def _compute_deadline(self):
        for t in self:
            hours = param(self.env, 'sla_' + (t.priority or 'normal'))
            t.deadline = t.opened_on + timedelta(hours=hours) if t.opened_on else False

    def _compute_sla(self):
        now = fields.Datetime.now()
        for t in self:
            end = t.resolved_on or now
            t.hours_open = int((end - t.opened_on).total_seconds() // 3600) if t.opened_on else 0
            t.past_sla = bool(t.deadline and t.state not in ('resolved', 'closed') and now > t.deadline)

    def _search_past_sla(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            return NotImplemented
        dom = [('state', 'not in', ('resolved', 'closed')), ('deadline', '<', fields.Datetime.now())]
        return dom if (operator == '=') == value else ['!'] + ['&'] + dom

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('mp.ticket') or 'New'
        recs = super().create(vals_list)
        for t in recs:
            t.coverage = t.asset_id.coverage
            if not t.amc_id and t.asset_id.amc_id and t.coverage == 'amc':
                t.amc_id = t.asset_id.amc_id
        return recs

    def action_assign(self):
        need(self.env, 'ochre_malharpumps.group_service_head', 'assign service tickets')
        for t in self:
            if not t.engineer_id:
                raise UserError(self.env._('Choose the service engineer first.'))
            t.state = 'assigned'
        return True

    def _own_or_head(self):
        for t in self:
            if self.env.su or is_director(self.env) or self.env.user.has_group('ochre_malharpumps.group_service_head'):
                continue
            if t.engineer_id != self.env.user:
                raise UserError(self.env._('%s is assigned to another engineer.', t.name))

    def action_start(self):
        need(self.env, 'ochre_malharpumps.group_service_exec', 'work on tickets')
        self._own_or_head()
        self.write({'state': 'in_progress'})
        return True

    def action_resolve(self):
        need(self.env, 'ochre_malharpumps.group_service_exec', 'resolve tickets')
        self._own_or_head()
        for t in self:
            if not t.resolution:
                raise UserError(self.env._('Write what was done before resolving %s.', t.name))
            t.write({'state': 'resolved', 'resolved_on': fields.Datetime.now()})
            t.activity_ids.action_feedback(feedback='Resolved')
        return True

    def action_close(self):
        need(self.env, 'ochre_malharpumps.group_service_head', 'close tickets')
        self.filtered(lambda t: t.state == 'resolved').write({'state': 'closed'})
        return True

    def action_spares_quote(self):
        self.ensure_one()
        need(self.env, 'ochre_malharpumps.group_service_exec', 'raise a spares quotation')
        spare = self.env.ref('ochre_malharpumps.product_spares_kit', raise_if_not_found=False)
        so = self.env['sale.order'].create({
            'partner_id': self.partner_id.id, 'origin': self.name,
            'order_line': [(0, 0, {'product_id': spare.id, 'product_uom_qty': 1})] if spare else [],
        })
        self.spares_order_id = so
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': so.id, 'view_mode': 'form'}


class MpAmc(models.Model):
    _name = 'mp.amc'
    _description = 'Annual maintenance contract'
    _inherit = ['mail.thread']
    _order = 'date_end'

    name = fields.Char(required=True, copy=False, readonly=True, default='New')
    partner_id = fields.Many2one('res.partner', string='Customer', required=True, index=True)
    asset_ids = fields.One2many('mp.asset', 'amc_id', string='Pumps covered')
    date_start = fields.Date(required=True)
    date_end = fields.Date(required=True)
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    value = fields.Monetary('Contract value')
    visits_per_year = fields.Integer(default=4)
    state = fields.Selection([('draft', 'Draft'), ('running', 'Running'), ('expired', 'Expired')], default='draft', tracking=True)
    next_visit = fields.Date('Next visit due')
    days_to_end = fields.Integer(compute='_compute_days')
    renewal_lead_id = fields.Many2one('crm.lead', string='Renewal opportunity', readonly=True)
    ticket_ids = fields.One2many('mp.ticket', 'amc_id')

    def _compute_days(self):
        today = fields.Date.context_today(self)
        for a in self:
            a.days_to_end = (a.date_end - today).days if a.date_end else 0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('mp.amc') or 'New'
        return super().create(vals_list)

    def action_start(self):
        need(self.env, 'ochre_malharpumps.group_service_head', 'start an AMC')
        for a in self:
            a.write({'state': 'running', 'next_visit': a.next_visit or a.date_start + relativedelta(months=12 // max(a.visits_per_year, 1))})
        return True

    @api.model
    def _cron_service(self):
        """Daily: open preventive tickets before AMC visits fall due, raise renewal opportunities, expire AMCs."""
        today = fields.Date.context_today(self)
        ahead = int(param(self.env, 'preventive_days'))
        renew = int(param(self.env, 'amc_renewal_days'))
        Ticket = self.env['mp.ticket'].sudo()
        for amc in self.sudo().search([('state', '=', 'running')]):
            if amc.date_end < today:
                amc.state = 'expired'
                continue
            if amc.next_visit and amc.next_visit <= today + timedelta(days=ahead):
                open_prev = Ticket.search_count([('amc_id', '=', amc.id), ('ticket_type', '=', 'preventive'),
                                                 ('state', 'not in', ('resolved', 'closed'))])
                if not open_prev and amc.asset_ids:
                    Ticket.create({'asset_id': amc.asset_ids[0].id, 'amc_id': amc.id, 'ticket_type': 'preventive',
                                   'priority': 'normal', 'complaint': 'Preventive visit due on %s for %d pumps' % (amc.next_visit, len(amc.asset_ids))})
                    amc.next_visit = amc.next_visit + relativedelta(months=12 // max(amc.visits_per_year, 1))
            if amc.date_end <= today + timedelta(days=renew) and not amc.renewal_lead_id:
                amc.renewal_lead_id = self.env['crm.lead'].sudo().create({
                    'name': 'AMC renewal: %s, %s' % (amc.partner_id.name, amc.name),
                    'partner_id': amc.partner_id.id, 'type': 'opportunity', 'mp_amc_id': amc.id,
                    'expected_revenue': amc.value * 1.08,
                    'date_deadline': amc.date_end,
                })
        return True
