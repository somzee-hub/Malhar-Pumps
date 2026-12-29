"""Castings by heat number, job work challans and machining inspection.

One inspection line records how many pieces were checked and rejected, on which machine, shift and heat.
Rejection by vendor and heat, and the scrap forecast, both read these lines.
"""
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import need

SHIFTS = [('day', 'Day'), ('night', 'Night')]
FOUNDRY_REASONS = ('porosity', 'crack', 'inclusion')


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    mp_jobwork_rate = fields.Float('Job work rate per piece', help='Rough machining done outside. Zero when no job work is needed.')
    mp_life_months = fields.Integer('Usual life in service (months)', help='Used to forecast spares for pumps already installed.')


class MpHeat(models.Model):
    _name = 'mp.heat'
    _description = 'Casting heat'
    _order = 'received_date desc, id desc'

    name = fields.Char('Heat number', required=True)
    product_id = fields.Many2one('product.product', string='Casting', required=True, index=True)
    vendor_id = fields.Many2one('res.partner', string='Foundry', required=True, index=True)
    job_id = fields.Many2one('mp.job', string='Works order', index=True, ondelete='set null')
    purchase_id = fields.Many2one('purchase.order', string='PO', ondelete='set null')
    grade = fields.Char('Material grade')
    received_date = fields.Date('Received on', default=fields.Date.context_today)
    qty = fields.Integer('Pieces')
    inspection_ids = fields.One2many('mp.inspection', 'heat_id')
    checked = fields.Integer(compute='_compute_reject', store=True)
    rejected = fields.Integer(compute='_compute_reject', store=True)
    reject_pct = fields.Float('Rejection (%)', compute='_compute_reject', store=True, digits=(6, 1), aggregator='avg')

    @api.depends('inspection_ids.checked', 'inspection_ids.rejected')
    def _compute_reject(self):
        for h in self:
            h.checked = sum(h.inspection_ids.mapped('checked'))
            h.rejected = sum(h.inspection_ids.mapped('rejected'))
            h.reject_pct = h.rejected / h.checked * 100.0 if h.checked else 0.0


class MpInspection(models.Model):
    _name = 'mp.inspection'
    _description = 'Machining inspection'
    _order = 'date desc, id desc'

    date = fields.Date(required=True, default=fields.Date.context_today)
    source = fields.Selection([('inhouse', 'Our machine'), ('jobwork', 'Job work')], default='inhouse', required=True)
    product_id = fields.Many2one('product.product', string='Part', required=True)
    heat_id = fields.Many2one('mp.heat', string='Heat number', index=True, ondelete='set null')
    vendor_id = fields.Many2one(related='heat_id.vendor_id', store=True, string='Foundry')
    workcenter_id = fields.Many2one('mrp.workcenter', string='Machine', index=True)
    shift = fields.Selection(SHIFTS, default='day')
    operator_id = fields.Many2one('hr.employee', string='Operator')
    jobwork_id = fields.Many2one('mp.jobwork', string='Job work challan', ondelete='cascade', index=True)
    machinist_id = fields.Many2one(related='jobwork_id.partner_id', store=True, string='Job worker')
    job_id = fields.Many2one('mp.job', string='Works order', index=True, ondelete='set null')
    checked = fields.Integer('Checked', required=True)
    rejected = fields.Integer('Rejected')
    reject_pct = fields.Float('Rejection (%)', compute='_compute_pct', store=True, digits=(6, 1), aggregator='avg')
    reason = fields.Selection([('porosity', 'Porosity'), ('crack', 'Crack'), ('inclusion', 'Sand inclusion'),
                               ('dimension', 'Wrong dimension'), ('finish', 'Poor finish')])
    fault = fields.Selection([('foundry', 'Foundry'), ('machining', 'Machining')], compute='_compute_fault', store=True, string='Caused by')

    _qty_ok = models.Constraint('CHECK (checked > 0 AND rejected >= 0 AND rejected <= checked)',
                                'Rejected pieces cannot be more than the pieces checked.')

    @api.depends('checked', 'rejected')
    def _compute_pct(self):
        for i in self:
            i.reject_pct = i.rejected / i.checked * 100.0 if i.checked else 0.0

    @api.depends('reason', 'rejected')
    def _compute_fault(self):
        for i in self:
            i.fault = False if not i.rejected or not i.reason else ('foundry' if i.reason in FOUNDRY_REASONS else 'machining')


class MpJobwork(models.Model):
    _name = 'mp.jobwork'
    _description = 'Job work challan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Challan', default='New', readonly=True, copy=False)
    partner_id = fields.Many2one('res.partner', string='Job worker', required=True, index=True, tracking=True)
    job_id = fields.Many2one('mp.job', string='Works order', index=True, ondelete='set null')
    project_id = fields.Many2one(related='job_id.project_id', store=True, string='Project')
    product_id = fields.Many2one('product.product', string='Casting', required=True)
    heat_id = fields.Many2one('mp.heat', string='Heat number', domain="[('product_id', '=', product_id)]")
    foundry_id = fields.Many2one(related='heat_id.vendor_id', store=True, string='Foundry')
    operation = fields.Char(default='Rough turning and boring')
    qty_sent = fields.Integer('Sent', required=True, default=1)
    date_sent = fields.Date('Sent on', default=fields.Date.context_today)
    date_due = fields.Date('Due back', required=True, default=lambda s: fields.Date.context_today(s) + timedelta(days=7), tracking=True)
    return_limit = fields.Date('GST return limit', compute='_compute_limit', store=True, help='Inputs sent for job work come back within one year.')
    rate = fields.Float('Rate per piece', compute='_compute_rate', store=True, readonly=False)
    state = fields.Selection([('draft', 'Draft'), ('out', 'With job worker'), ('done', 'Returned')], default='draft', tracking=True, required=True)
    now_ok = fields.Integer('Good pieces now')
    now_rejected = fields.Integer('Rejected now')
    now_reason = fields.Selection(lambda s: s.env['mp.inspection']._fields['reason'].selection, string='Reason')
    inspection_ids = fields.One2many('mp.inspection', 'jobwork_id', string='Receipts')
    qty_back = fields.Integer('Back', compute='_compute_back', store=True)
    qty_rejected = fields.Integer('Rejected', compute='_compute_back', store=True)
    qty_out = fields.Integer('Still outside', compute='_compute_back', store=True)
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    cost = fields.Monetary('Job work cost', compute='_compute_back', store=True)
    scrap_loss = fields.Monetary('Casting loss', compute='_compute_back', store=True, help='Castings spoiled in machining. Foundry faults are replaced by the foundry.')
    overdue_days = fields.Integer('Days overdue', compute='_compute_overdue', search='_search_overdue')

    _sent_ok = models.Constraint('CHECK (qty_sent > 0)', 'Send at least one piece.')

    @api.depends('date_sent')
    def _compute_limit(self):
        for w in self:
            w.return_limit = w.date_sent + relativedelta(years=1) if w.date_sent else False

    @api.depends('product_id')
    def _compute_rate(self):
        for w in self:
            w.rate = w.product_id.mp_jobwork_rate

    @api.depends('qty_sent', 'rate', 'state', 'inspection_ids.checked', 'inspection_ids.rejected', 'inspection_ids.fault')
    def _compute_back(self):
        for w in self:
            w.qty_back = sum(w.inspection_ids.mapped('checked'))
            w.qty_rejected = sum(w.inspection_ids.mapped('rejected'))
            w.qty_out = w.qty_sent - w.qty_back if w.state == 'out' else 0
            spoiled = sum(w.inspection_ids.filtered(lambda i: i.fault == 'machining').mapped('rejected'))
            w.cost = (w.qty_back - spoiled) * w.rate
            w.scrap_loss = spoiled * w.product_id.standard_price

    def _compute_overdue(self):
        today = fields.Date.context_today(self)
        for w in self:
            w.overdue_days = max((today - w.date_due).days, 0) if w.state == 'out' and w.date_due else 0

    def _search_overdue(self, operator, value):
        if operator == '>' and value == 0:
            return [('state', '=', 'out'), ('date_due', '<', fields.Date.context_today(self))]
        return NotImplemented

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('mp.jobwork') or 'New'
        return super().create(vals_list)

    def action_send(self):
        need(self.env, 'ochre_malharpumps.group_purchase_exec', 'send castings for job work')
        self.filtered(lambda w: w.state == 'draft').write({'state': 'out'})
        return True

    def action_receive(self):
        need(self.env, 'ochre_malharpumps.group_purchase_exec', 'receive job work')
        for w in self:
            total = w.now_ok + w.now_rejected
            if w.state != 'out':
                raise UserError(self.env._('%s is not with the job worker.', w.name))
            if total <= 0:
                raise UserError(self.env._('Enter the good and rejected pieces that came back.'))
            if total > w.qty_out:
                raise UserError(self.env._('Only %(n)d pieces of %(c)s are outside.', n=w.qty_out, c=w.name))
            if w.now_rejected and not w.now_reason:
                raise UserError(self.env._('Choose the reason for rejection.'))
            self.env['mp.inspection'].sudo().create({
                'source': 'jobwork', 'jobwork_id': w.id, 'product_id': w.product_id.id, 'heat_id': w.heat_id.id, 'job_id': w.job_id.id,
                'shift': False, 'checked': total, 'rejected': w.now_rejected, 'reason': w.now_reason if w.now_rejected else False})
            vals = {'now_ok': 0, 'now_rejected': 0, 'now_reason': False}
            if w.qty_out == 0:
                vals['state'] = 'done'
            w.write(vals)
        return True


class MpJob(models.Model):
    _inherit = 'mp.job'

    heat_ids = fields.One2many('mp.heat', 'job_id', string='Casting heats')
    jobwork_ids = fields.One2many('mp.jobwork', 'job_id', string='Job work')

    def action_open_jobwork(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mp.jobwork', 'view_mode': 'list,form', 'name': self.env._('Job work'),
                'domain': [('job_id', '=', self.id)], 'context': {'default_job_id': self.id}}


class MrpWorkorder(models.Model):
    _inherit = 'mrp.workorder'

    mp_shift = fields.Selection(SHIFTS, string='Shift', default='day')
