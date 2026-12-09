from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import is_director, param


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    mp_install = fields.Boolean('Installation in our scope')
    mp_export = fields.Boolean('Export order')
    mp_tpi = fields.Boolean('Third-party inspection')
    mp_tpi_agency = fields.Char('Inspection agency')
    mp_promised_date = fields.Date('Promised dispatch date')
    mp_margin_floor = fields.Float('Margin floor (%)', compute='_compute_mp_margin')
    mp_margin_pct = fields.Float('Margin on cost (%)', compute='_compute_mp_margin')
    mp_below_floor = fields.Boolean(compute='_compute_mp_margin')
    mp_margin_approved = fields.Boolean('Margin approved', copy=False, tracking=True)
    mp_margin_approved_by = fields.Many2one('res.users', copy=False, readonly=True)
    mp_margin_reason = fields.Char('Reason for approval', copy=False)
    mp_revision = fields.Integer('Revision', default=0, copy=False)
    mp_job_ids = fields.One2many('mp.job', 'sale_id', string='Works orders')
    mp_job_count = fields.Integer(compute='_compute_mp_job_count')

    @api.depends('order_line.margin', 'amount_untaxed')
    def _compute_mp_margin(self):
        floor = param(self.env, 'margin_floor')
        for order in self:
            pct = (order.sudo().margin / order.amount_untaxed * 100.0) if order.amount_untaxed else 0.0
            order.mp_margin_floor = floor
            order.mp_margin_pct = pct
            order.mp_below_floor = bool(order.order_line) and pct < floor

    def _compute_mp_job_count(self):
        for order in self:
            order.mp_job_count = len(order.mp_job_ids)

    def write(self, vals):
        priced = {'order_line'} & set(vals)
        if priced and not self.env.context.get('mp_no_revision'):
            for order in self.filtered(lambda o: o.state in ('draft', 'sent') and o.mp_margin_approved):
                order.sudo().write({'mp_margin_approved': False, 'mp_margin_approved_by': False})
        res = super().write(vals)
        if priced and not self.env.context.get('mp_no_revision'):
            for order in self.filtered(lambda o: o.state == 'sent'):
                super(SaleOrder, order.sudo()).write({'mp_revision': order.mp_revision + 1})
        return res

    def action_mp_approve_margin(self):
        if not is_director(self.env):
            raise UserError(self.env._('Only a Director can approve a quotation below the margin floor.'))
        for order in self:
            order.sudo().with_context(mp_no_revision=True).write({
                'mp_margin_approved': True, 'mp_margin_approved_by': self.env.user.id,
                'mp_margin_reason': order.mp_margin_reason or 'Approved by Director',
            })
            order.message_post(body=self.env._('Margin of %(m).1f%% approved below the %(f).0f%% floor by %(u)s.',
                                               m=order.mp_margin_pct, f=order.mp_margin_floor, u=self.env.user.name))
        return True

    def action_confirm(self):
        for order in self:
            if order.mp_below_floor and not order.mp_margin_approved:
                raise UserError(self.env._(
                    'Margin is %(m).1f%%, below the %(f).0f%% floor. A Director must approve this quotation before it is confirmed.',
                    m=order.mp_margin_pct, f=order.mp_margin_floor))
        res = super().action_confirm()
        for order in self:
            if not order.mp_job_ids and order._mp_pump_lines():
                self.env['mp.job'].sudo()._create_from_order(order)
        return res

    def _mp_pump_lines(self):
        models_by_product = {m.product_id.id: m for m in self.env['mp.pump.model'].sudo().search([])}
        return [(line, models_by_product[line.product_id.id]) for line in self.order_line
                if line.product_id.id in models_by_product]

    def action_mp_open_jobs(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('ochre_malharpumps.action_mp_job')
        if len(self.mp_job_ids) == 1:
            action.update({'res_id': self.mp_job_ids.id, 'view_mode': 'form', 'views': [(False, 'form')]})
        else:
            action['domain'] = [('sale_id', '=', self.id)]
        return action


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    mp_job_id = fields.Many2one('mp.job', string='Works order', index=True)

    def _approval_allowed(self):
        allowed = super()._approval_allowed()
        if allowed and self.amount_untaxed > param(self.env, 'po_director_limit') and not is_director(self.env):
            return False
        return allowed

    def button_approve(self, force=False):
        for po in self:
            if po.state == 'to approve' and not self.env.su and po.create_uid == self.env.user and not is_director(self.env):
                raise UserError(self.env._('You raised %(po)s, so someone else must approve it.', po=po.name))
            if po.state == 'to approve' and not po._approval_allowed():
                raise UserError(self.env._('%(po)s is above your approval limit. It needs the Purchase Head, or a Director above %(l)s.',
                                           po=po.name, l=int(param(self.env, 'po_director_limit'))))
        return super().button_approve(force=force)
