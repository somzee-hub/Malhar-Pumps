from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import FIRE_CATEGORIES, METER_CATEGORIES, is_director, need, param

TEST_FIELDS = {'test_flow', 'test_head', 'test_power_kw', 'head_150', 'shutoff_head', 'hydro_pressure',
               'hydro_minutes', 'leak', 'meter_error', 'test_date', 'tested_by'}


class JobUnit(models.Model):
    _name = 'mp.job.unit'
    _description = 'Pump or meter unit on a works order'
    _order = 'job_id, sequence, id'

    job_id = fields.Many2one('mp.job', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    serial = fields.Char('Serial number', required=True)
    model_id = fields.Many2one('mp.pump.model', required=True)
    category = fields.Selection(related='model_id.category')
    is_meter = fields.Boolean(related='model_id.is_meter')
    is_fire = fields.Boolean(related='model_id.is_fire')
    rated_flow = fields.Float('Rated flow (m3/h)')
    rated_head = fields.Float('Rated head (m)')
    motor_kw = fields.Float('Motor (kW)')
    test_flow = fields.Float('Measured flow (m3/h)')
    test_head = fields.Float('Measured head (m)')
    test_power_kw = fields.Float('Input power (kW)')
    test_efficiency = fields.Float('Efficiency (%)', compute='_compute_result', store=True, digits=(6, 1))
    head_150 = fields.Float('Head at 150% flow (m)')
    shutoff_head = fields.Float('Shut-off head (m)')
    hydro_required = fields.Float('Hydro test pressure needed (kg/cm2)', compute='_compute_result', store=True, digits=(6, 1))
    hydro_pressure = fields.Float('Hydro test pressure (kg/cm2)')
    hydro_minutes = fields.Integer('Held for (min)')
    leak = fields.Boolean('Leak seen')
    meter_error = fields.Float('Meter error (%)', digits=(6, 2))
    test_date = fields.Date('Tested on')
    tested_by = fields.Many2one('res.users')
    attempts = fields.Integer('Test attempts', default=0)
    history = fields.Text('Earlier attempts')
    test_result = fields.Selection([('pending', 'Not tested'), ('pass', 'Passed'), ('fail', 'Failed')],
                                   compute='_compute_result', store=True, string='Result')
    fail_reason = fields.Char(compute='_compute_result', store=True)
    asset_id = fields.Many2one('mp.asset', string='Installed pump', readonly=True)

    @api.depends('test_flow', 'test_head', 'test_power_kw', 'head_150', 'shutoff_head', 'hydro_pressure',
                 'hydro_minutes', 'leak', 'meter_error', 'test_date', 'rated_flow', 'rated_head', 'model_id')
    def _compute_result(self):
        p = lambda k: param(self.env, k)
        for u in self:
            hyd = 9.81 * u.test_flow * u.test_head / 3600.0
            u.test_efficiency = (hyd / u.test_power_kw * 100.0) if u.test_power_kw else 0.0
            u.hydro_required = round(p('hydro_factor') * (u.shutoff_head or u.rated_head * 1.2) / 10.0, 1)
            if not u.test_date:
                u.test_result, u.fail_reason = 'pending', False
                continue
            reasons = []
            if u.model_id.category in METER_CATEGORIES:
                limit = p('meter_error_pct') if u.model_id.category == 'flowmeter' else p('water_meter_error_pct')
                if abs(u.meter_error) > limit:
                    reasons.append('error %.2f%% over %.1f%%' % (u.meter_error, limit))
            else:
                if u.test_flow < u.rated_flow * (1 - p('flow_tol') / 100.0):
                    reasons.append('flow %.1f against %.1f m3/h' % (u.test_flow, u.rated_flow))
                if u.test_head < u.rated_head * (1 - p('head_tol') / 100.0):
                    short = (1 - u.test_head / u.rated_head) * 100 if u.rated_head else 0
                    reasons.append('head %.1f m, %.1f%% short of %.1f m' % (u.test_head, short, u.rated_head))
                if u.test_power_kw and u.model_id.efficiency and u.test_efficiency < u.model_id.efficiency - p('eff_tol'):
                    reasons.append('efficiency %.1f%% against %.0f%%' % (u.test_efficiency, u.model_id.efficiency))
                if u.model_id.category in FIRE_CATEGORIES and u.model_id.category == 'fire':
                    if u.head_150 < u.rated_head * p('fire_150_head_pct') / 100.0:
                        reasons.append('head at 150%% flow %.1f m, below %.0f%% of rated' % (u.head_150, p('fire_150_head_pct')))
                    if u.shutoff_head > u.rated_head * p('fire_shutoff_pct') / 100.0:
                        reasons.append('shut-off head %.1f m, above %.0f%% of rated' % (u.shutoff_head, p('fire_shutoff_pct')))
                if u.hydro_pressure < u.hydro_required - 1e-6:
                    reasons.append('hydro %.1f against %.1f kg/cm2' % (u.hydro_pressure, u.hydro_required))
                if u.hydro_minutes < p('hydro_minutes'):
                    reasons.append('hydro held %d min' % u.hydro_minutes)
                if u.leak:
                    reasons.append('leak in hydro test')
            u.test_result = 'fail' if reasons else 'pass'
            u.fail_reason = ', '.join(reasons) if reasons else False

    def write(self, vals):
        if TEST_FIELDS & set(vals) and not self.env.su:
            need(self.env, 'ochre_malharpumps.group_qc_exec', 'enter test readings')
            if any(u.job_id.stage != 'testing' for u in self):
                raise UserError(self.env._('Test readings can be entered only while the works order is in Performance Testing.'))
        return super().write(vals)

    def action_record_test(self):
        need(self.env, 'ochre_malharpumps.group_qc_exec', 'record a test')
        for u in self:
            if u.job_id.stage != 'testing':
                raise UserError(self.env._('Test readings can be entered only while the works order is in Performance Testing.'))
            if not u.is_meter and (not u.test_flow or not u.test_head):
                raise UserError(self.env._('Enter the measured flow and head for %s.', u.serial))
            u.write({'test_date': fields.Date.context_today(self), 'tested_by': self.env.user.id, 'attempts': u.attempts + 1})
        return True

    def action_retest(self):
        need(self.env, 'ochre_malharpumps.group_qc_exec', 'open a retest')
        for u in self:
            if u.test_result != 'fail':
                raise UserError(self.env._('Only a failed unit is retested.'))
            note = '%s: attempt %d failed, %s' % (u.test_date, u.attempts, u.fail_reason)
            u.write({'history': ((u.history + '\n') if u.history else '') + note, 'test_date': False, 'tested_by': False})
            u.job_id.message_post(body=self.env._('%(s)s opened for retest after: %(r)s', s=u.serial, r=note))
        return True


class JobMaterial(models.Model):
    _name = 'mp.job.material'
    _description = 'Material needed for a works order'
    _order = 'job_id, long_lead desc, id'

    job_id = fields.Many2one('mp.job', required=True, ondelete='cascade', index=True)
    product_id = fields.Many2one('product.product', required=True)
    qty = fields.Float('Needed', digits='Product Unit')
    long_lead = fields.Boolean('Long lead')
    source = fields.Selection([('buy', 'Buy for this order'), ('stock', 'From stock')], default='buy', required=True)
    vendor_id = fields.Many2one('res.partner', string='Vendor')
    purchase_line_id = fields.Many2one('purchase.order.line', string='PO line', readonly=True)
    purchase_id = fields.Many2one(related='purchase_line_id.order_id', string='PO')
    unit_cost = fields.Float(compute='_compute_qty')
    ordered_qty = fields.Float('Ordered', compute='_compute_qty')
    received_qty = fields.Float('Received', compute='_compute_qty')
    expected_date = fields.Date('Expected', compute='_compute_qty')
    late_days = fields.Integer('Days late', compute='_compute_qty')
    status = fields.Selection([('to_order', 'To order'), ('rfq', 'RFQ'), ('ordered', 'Ordered'), ('late', 'Late'),
                               ('received', 'Received'), ('stock', 'From stock')], compute='_compute_qty')

    def _compute_qty(self):
        today = fields.Date.context_today(self)
        for m in self:
            pl = m.purchase_line_id.sudo()
            m.unit_cost = pl.price_unit if pl else m.product_id.standard_price
            if m.source == 'stock':
                m.ordered_qty = m.received_qty = m.qty
                m.expected_date, m.late_days, m.status = False, 0, 'stock'
                continue
            confirmed = pl and pl.order_id.state == 'purchase'
            m.ordered_qty = pl.product_qty if confirmed else 0.0
            m.received_qty = pl.qty_received if pl else 0.0
            m.expected_date = pl.date_planned.date() if pl and pl.date_planned else False
            m.late_days = max((today - m.expected_date).days, 0) if m.expected_date and m.received_qty < m.qty else 0
            if not pl:
                m.status = 'to_order'
            elif not confirmed:
                m.status = 'rfq'
            elif m.received_qty >= m.qty - 1e-6:
                m.status = 'received'
            elif m.late_days:
                m.status = 'late'
            else:
                m.status = 'ordered'


class JobDocument(models.Model):
    _name = 'mp.job.document'
    _description = 'Datasheet or drawing sent for customer approval'
    _order = 'job_id, id'

    job_id = fields.Many2one('mp.job', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True)
    doc_type = fields.Selection([('datasheet', 'Datasheet'), ('ga_drawing', 'GA drawing'), ('curve', 'Performance curve'),
                                 ('pid', 'Layout and P&ID'), ('qap', 'Quality plan'), ('production', 'Production drawing')], required=True)
    revision = fields.Integer(default=0)
    rev_label = fields.Char('Rev.', compute='_compute_days')
    state = fields.Selection([('draft', 'Being prepared'), ('submitted', 'With customer'), ('comments', 'Back with comments'),
                              ('approved', 'Approved')], default='draft', required=True)
    submitted_date = fields.Date('Sent on')
    submitted_by = fields.Many2one('res.users')
    approved_date = fields.Date('Approved on')
    approved_by = fields.Many2one('res.users', string='Approval recorded by')
    remarks = fields.Char()
    attachment = fields.Binary()
    attachment_name = fields.Char()
    days_with_customer = fields.Integer(compute='_compute_days')
    late = fields.Boolean(compute='_compute_days')

    def _compute_days(self):
        today = fields.Date.context_today(self)
        limit = param(self.env, 'drawing_days')
        for d in self:
            d.rev_label = 'R%d' % d.revision
            if d.submitted_date and d.state in ('submitted', 'approved'):
                end = d.approved_date if d.state == 'approved' and d.approved_date else today
                d.days_with_customer = (end - d.submitted_date).days
            else:
                d.days_with_customer = 0
            d.late = d.state == 'submitted' and d.days_with_customer > limit

    def action_submit(self):
        need(self.env, 'ochre_malharpumps.group_eng_exec', 'send drawings to the customer')
        if any(d.doc_type == 'production' for d in self):
            raise UserError(self.env._('Production drawings stay in the factory. The Engineering Head releases them.'))
        self.write({'state': 'submitted', 'submitted_date': fields.Date.context_today(self), 'submitted_by': self.env.user.id})
        return True

    def action_comments(self):
        need(self.env, 'ochre_malharpumps.group_eng_exec', 'record customer comments')
        for d in self:
            d.write({'state': 'comments', 'revision': d.revision + 1})
        return True

    def action_approve(self):
        for d in self:
            if not self.env.su and not self.env.user.has_group('ochre_malharpumps.group_eng_head') and not is_director(self.env):
                raise UserError(self.env._('Only the Engineering Head records a customer approval.'))
            if d.state != 'submitted' and d.doc_type != 'production':
                raise UserError(self.env._('%s is not with the customer.', d.name))
            if d.submitted_by == self.env.user and not self.env.su and not is_director(self.env):
                raise UserError(self.env._('You sent %s, so someone else must record the approval.', d.name))
            d.write({'state': 'approved', 'approved_date': fields.Date.context_today(self), 'approved_by': self.env.user.id})
        return True


class JobCheck(models.Model):
    _name = 'mp.job.check'
    _description = 'Checklist line on a works order'
    _order = 'job_id, kind, sequence, id'

    job_id = fields.Many2one('mp.job', required=True, ondelete='cascade', index=True)
    kind = fields.Selection([('production', 'Production'), ('qc', 'Final QC'), ('commissioning', 'Commissioning')], required=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True)
    done = fields.Boolean(readonly=True)
    done_by = fields.Many2one('res.users', readonly=True)
    done_date = fields.Date(readonly=True)

    def action_toggle(self):
        for c in self:
            grp = 'ochre_malharpumps.group_%s_exec' % {'production': 'prod', 'qc': 'qc', 'commissioning': 'service'}[c.kind]
            need(self.env, grp, 'tick this checklist')
            if c.done:
                c.write({'done': False, 'done_by': False, 'done_date': False})
            else:
                c.write({'done': True, 'done_by': self.env.user.id, 'done_date': fields.Date.context_today(self)})
        return True


class JobMilestone(models.Model):
    _name = 'mp.job.milestone'
    _description = 'Payment milestone'
    _order = 'job_id, sequence, id'

    job_id = fields.Many2one('mp.job', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    kind = fields.Selection([('advance', 'Advance'), ('dispatch', 'Before dispatch'), ('commissioning', 'After commissioning')], required=True)
    name = fields.Char(required=True)
    pct = fields.Float('Share (%)')
    currency_id = fields.Many2one(related='job_id.currency_id')
    amount = fields.Monetary(compute='_compute_amount', store=True)
    due_date = fields.Date()
    received_amount = fields.Monetary('Received', readonly=True)
    received_date = fields.Date(readonly=True)
    balance = fields.Monetary(compute='_compute_balance')
    state = fields.Selection([('pending', 'Pending'), ('partial', 'Part received'), ('received', 'Received')], compute='_compute_state', store=True)
    overdue_days = fields.Integer(compute='_compute_overdue')
    payment_ids = fields.One2many('account.payment', 'mp_milestone_id', string='Receipts')

    @api.depends('job_id.total', 'pct')
    def _compute_amount(self):
        for m in self:
            m.amount = round(m.job_id.total * m.pct / 100.0, 0)

    @api.depends('amount', 'received_amount')
    def _compute_balance(self):
        for m in self:
            m.balance = max(m.amount - m.received_amount, 0.0)

    @api.depends('amount', 'received_amount')
    def _compute_state(self):
        for m in self:
            if m.amount and m.received_amount >= m.amount - 1:
                m.state = 'received'
            elif m.received_amount:
                m.state = 'partial'
            else:
                m.state = 'pending'

    def _compute_overdue(self):
        today = fields.Date.context_today(self)
        for m in self:
            m.overdue_days = (today - m.due_date).days if m.due_date and m.state != 'received' and m.due_date < today else 0


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    mp_milestone_id = fields.Many2one('mp.job.milestone', string='Payment milestone', index=True)
