import uuid
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import (STAGES, STAGE_KEYS, STAGE_NAMES, STAGE_OWNER, inr, is_director, need, param)


class MpJob(models.Model):
    _name = 'mp.job'
    _description = 'Works order'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Works order', required=True, copy=False, readonly=True, default='New', tracking=True)
    sale_id = fields.Many2one('sale.order', string='Sales order', required=True, readonly=True, index=True)
    partner_id = fields.Many2one('res.partner', string='Customer', required=True, index=True)
    user_id = fields.Many2one('res.users', string='Salesperson', index=True, tracking=True)
    engineer_id = fields.Many2one('res.users', string='Design engineer', tracking=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, required=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    stage = fields.Selection(STAGES, default='order', required=True, tracking=True, index=True, group_expand='_expand_stages')
    stage_date = fields.Date('In this stage since', default=fields.Date.context_today, readonly=True)
    order_date = fields.Date('Order date', default=fields.Date.context_today)
    promised_date = fields.Date('Promised dispatch date', tracking=True)
    priority = fields.Selection([('0', 'Normal'), ('1', 'High')], default='0')
    install = fields.Boolean('Installation in our scope')
    export = fields.Boolean('Export order')
    tpi_required = fields.Boolean('Third-party inspection')
    tpi_agency = fields.Char('Inspection agency')
    tpi_witnessed = fields.Boolean('Inspection witnessed', tracking=True)
    tpi_by = fields.Char('Witnessed by')
    tpi_date = fields.Date('Inspection date')
    is_fire = fields.Boolean(compute='_compute_kind', store=True)
    summary = fields.Char('Pumps', compute='_compute_kind', store=True)
    unit_count = fields.Integer(compute='_compute_kind', store=True)

    value = fields.Monetary('Order value (before GST)', compute='_compute_money', store=True)
    total = fields.Monetary('Order value (with GST)', compute='_compute_money', store=True)
    received = fields.Monetary('Received', compute='_compute_received')
    outstanding = fields.Monetary('Balance with customer', compute='_compute_received')
    advance_due = fields.Monetary('Advance due', compute='_compute_received')
    advance_short = fields.Monetary('Advance not received', compute='_compute_received')
    dispatch_short = fields.Monetary('Due before dispatch not received', compute='_compute_received')

    unit_ids = fields.One2many('mp.job.unit', 'job_id', string='Units')
    material_ids = fields.One2many('mp.job.material', 'job_id', string='Materials')
    document_ids = fields.One2many('mp.job.document', 'job_id', string='Datasheets and drawings')
    check_ids = fields.One2many('mp.job.check', 'job_id', string='Checklists')
    production_check_ids = fields.One2many('mp.job.check', 'job_id', domain=[('kind', '=', 'production')], string='Production checklist')
    commissioning_check_ids = fields.One2many('mp.job.check', 'job_id', domain=[('kind', '=', 'commissioning')], string='Commissioning checklist')
    milestone_ids = fields.One2many('mp.job.milestone', 'job_id', string='Payment plan')
    production_ids = fields.One2many('mrp.production', 'mp_job_id', string='Manufacturing orders')
    purchase_ids = fields.One2many('purchase.order', 'mp_job_id', string='Purchase orders')
    asset_ids = fields.One2many('mp.asset', 'job_id', string='Installed pumps')
    override_ids = fields.One2many('mp.gate.override', 'job_id', string='Gate overrides')
    invoice_ids = fields.Many2many('account.move', compute='_compute_invoices', string='Invoices')
    invoice_count = fields.Integer(compute='_compute_invoices')

    lr_number = fields.Char('LR number')
    transporter = fields.Char()
    vehicle_no = fields.Char('Vehicle number')
    eway_bill = fields.Char('E-way bill')
    shipping_bill = fields.Char('Shipping bill (export)')
    dispatch_date = fields.Date(tracking=True)
    delivered_date = fields.Date('Delivered on')
    site_ready = fields.Boolean('Site ready for commissioning', tracking=True)
    wasted_visits = fields.Integer('Wasted site visits')
    wasted_cost = fields.Monetary('Cost of wasted visits')
    commissioning_date = fields.Date(tracking=True)
    closed_date = fields.Date()
    notes = fields.Html()
    token = fields.Char(copy=False, default=lambda s: uuid.uuid4().hex, readonly=True)

    days_in_stage = fields.Integer(compute='_compute_status')
    delay_days = fields.Integer('Days late', compute='_compute_status')
    blocker = fields.Char('What is stopping it', compute='_compute_status')
    next_stage_name = fields.Char(compute='_compute_status')
    override_count = fields.Integer(compute='_compute_status')

    # ------------------------------------------------------------------ computes
    def _expand_stages(self, stages, domain):
        return STAGE_KEYS

    @api.depends('unit_ids.model_id')
    def _compute_kind(self):
        for job in self:
            models_ = job.unit_ids.mapped('model_id')
            job.is_fire = any(m.is_fire for m in models_)
            parts = []
            for m in models_:
                parts.append('%s x %d' % (m.code, len(job.unit_ids.filtered(lambda u: u.model_id == m))))
            job.summary = ', '.join(parts)
            job.unit_count = len(job.unit_ids)

    @api.depends('sale_id.amount_untaxed', 'sale_id.amount_total')
    def _compute_money(self):
        for job in self:
            job.value = job.sale_id.amount_untaxed
            job.total = job.sale_id.amount_total

    @api.depends('milestone_ids.received_amount', 'milestone_ids.amount')
    def _compute_received(self):
        for job in self:
            ms = job.milestone_ids
            job.received = sum(ms.mapped('received_amount'))
            job.outstanding = max(job.total - job.received, 0.0) if job.stage in ('dispatched', 'commissioning', 'closed') else 0.0
            adv = ms.filtered(lambda m: m.kind == 'advance')
            job.advance_due = sum(adv.mapped('amount'))
            job.advance_short = max(sum(adv.mapped('amount')) - sum(adv.mapped('received_amount')), 0.0)
            before = ms.filtered(lambda m: m.kind in ('advance', 'dispatch'))
            job.dispatch_short = max(sum(before.mapped('amount')) - sum(before.mapped('received_amount')), 0.0)

    def _compute_invoices(self):
        for job in self:
            inv = job.sale_id.sudo().invoice_ids.filtered(lambda m: m.state != 'cancel')
            job.invoice_ids = inv
            job.invoice_count = len(inv)

    def _compute_status(self):
        today = fields.Date.context_today(self)
        for job in self:
            job.days_in_stage = (today - job.stage_date).days if job.stage_date else 0
            done = job.stage in ('dispatched', 'commissioning', 'closed')
            ref = job.dispatch_date if done else today
            job.delay_days = max((ref - job.promised_date).days, 0) if job.promised_date and ref else 0
            nxt = job._next_stage()
            job.next_stage_name = STAGE_NAMES.get(nxt, '')
            issues = job._gate_issues(nxt) if nxt else []
            job.blocker = '; '.join(i[0] for i in issues[:2]) + ('; and %d more' % (len(issues) - 2) if len(issues) > 2 else '') if issues else ''
            job.override_count = len(job.override_ids)

    # ------------------------------------------------------------------ create
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('mp.job') or 'New'
        return super().create(vals_list)

    def write(self, vals):
        if 'stage' in vals and not self.env.context.get('mp_stage_move') and not self.env.su:
            raise UserError(self.env._('Use Move to next stage. Stages cannot be changed by hand.'))
        return super().write(vals)

    @api.model
    def _create_from_order(self, order):
        today = fields.Date.context_today(self)
        pairs = order._mp_pump_lines()
        lead = order.opportunity_id
        lead_days = max([m.lead_days for _, m in pairs] or [21])
        job = self.create({
            'sale_id': order.id,
            'partner_id': order.partner_id.id,
            'user_id': order.user_id.id,
            'install': order.mp_install,
            'export': order.mp_export,
            'tpi_required': order.mp_tpi or any(m.is_fire for _, m in pairs),
            'tpi_agency': order.mp_tpi_agency or ('TAC approved consultant' if any(m.is_fire for _, m in pairs) else False),
            'order_date': today,
            'promised_date': order.mp_promised_date or today + timedelta(days=lead_days + 14),
        })
        units, materials = [], {}
        n = 0
        for line, model in pairs:
            flow = lead.mp_flow if lead and lead.mp_model_id == model and lead.mp_flow else round((model.flow_min + model.flow_max) / 2, 1)
            head = lead.mp_head if lead and lead.mp_model_id == model and lead.mp_head else round((model.head_min + model.head_max) / 2, 1)
            for _i in range(int(line.product_uom_qty)):
                n += 1
                units.append({
                    'job_id': job.id, 'model_id': model.id, 'sequence': n,
                    'serial': '%s-%s-%02d' % (model.code, job.name.split('/')[-1], n),
                    'rated_flow': 0.0 if model.is_meter else flow,
                    'rated_head': 0.0 if model.is_meter else head,
                    'motor_kw': model.motor_kw,
                })
            bom = self.env['mrp.bom']._bom_find(model.product_id)[model.product_id]
            for bl in bom.bom_line_ids:
                key = bl.product_id.id
                materials.setdefault(key, {'job_id': job.id, 'product_id': key, 'qty': 0.0,
                                           'long_lead': bl.product_id.product_tmpl_id.mp_long_lead,
                                           'vendor_id': bl.product_id.seller_ids[:1].partner_id.id,
                                           'source': 'stock' if bl.product_id.product_tmpl_id.mp_from_stock else 'buy'})
                materials[key]['qty'] += bl.product_qty * line.product_uom_qty
        self.env['mp.job.unit'].create(units)
        self.env['mp.job.material'].create(list(materials.values()))
        docs = [('datasheet', 'Pump datasheet'), ('ga_drawing', 'GA drawing'), ('curve', 'Performance curve')]
        if any(m.is_meter for _, m in pairs) and all(m.is_meter for _, m in pairs):
            docs = [('datasheet', 'Meter datasheet'), ('ga_drawing', 'Dimensional drawing')]
        if job.is_fire:
            docs.append(('pid', 'Fire pump room layout and P&ID'))
        if job.tpi_required:
            docs.append(('qap', 'Quality assurance plan'))
        self.env['mp.job.document'].create([{'job_id': job.id, 'doc_type': t, 'name': nm} for t, nm in docs])
        tmpl = self.env['mp.checklist.template'].search([])
        checks = [{'job_id': job.id, 'kind': t.kind, 'name': t.name, 'sequence': t.sequence}
                  for t in tmpl if (t.kind == 'production' or job.install) and (not t.fire_only or job.is_fire)]
        self.env['mp.job.check'].create(checks)
        adv = param(self.env, 'export_advance_pct') if job.export else param(self.env, 'advance_pct')
        comm = param(self.env, 'commissioning_pct') if job.install else 0.0
        plan = [('advance', 'Advance with order', adv, today + timedelta(days=7)),
                ('dispatch', 'Balance before dispatch', 100.0 - adv - comm, job.promised_date)]
        if comm:
            plan.append(('commissioning', 'After commissioning', comm, job.promised_date + timedelta(days=30)))
        self.env['mp.job.milestone'].create([
            {'job_id': job.id, 'kind': k, 'name': nm, 'pct': p, 'due_date': d, 'sequence': i}
            for i, (k, nm, p, d) in enumerate(plan)])
        order.message_post(body=self.env._('Works order %s opened.', job.name))
        return job

    # ------------------------------------------------------------------ gates
    def _next_stage(self):
        self.ensure_one()
        if self.stage == 'closed':
            return False
        if self.stage == 'dispatched':
            return 'commissioning' if self.install else 'closed'
        return STAGE_KEYS[STAGE_KEYS.index(self.stage) + 1]

    def _gate_issues(self, target):
        """List of (text, overridable) that block the move out of the current stage."""
        self.ensure_one()
        issues = []
        today = fields.Date.context_today(self)
        st = self.stage
        if st == 'order':
            if self.advance_short > 1:
                days = (today - self.order_date).days if self.order_date else 0
                issues.append(('Advance of %s not received, %d days after order' % (inr(self.advance_short), days), True))
        elif st == 'design':
            if not self.engineer_id:
                issues.append(('No design engineer assigned', False))
            for d in self.document_ids.filtered(lambda d: d.state != 'approved'):
                txt = '%s %s' % (d.name, {'draft': 'not sent to customer', 'submitted': 'with customer %d days' % d.days_with_customer,
                                          'comments': 'back with comments'}[d.state])
                issues.append((txt, True))
        elif st == 'material':
            for m in self.material_ids.filtered(lambda m: m.source == 'buy' and m.long_lead):
                if m.ordered_qty < m.qty - 1e-6:
                    issues.append(('%s not ordered' % m.product_id.display_name, False))
                elif m.received_qty < m.qty - 1e-6:
                    issues.append(('%s not received%s' % (m.product_id.display_name, (', %d days late' % m.late_days) if m.late_days else ''), True))
        elif st == 'production':
            if not self.production_ids:
                issues.append(('No manufacturing order', False))
            for mo in self.production_ids.filtered(lambda p: p.state not in ('done', 'cancel')):
                issues.append(('%s not finished' % mo.name, False))
            open_checks = self.production_check_ids.filtered(lambda c: not c.done)
            if open_checks:
                issues.append(('%d production checks open' % len(open_checks), False))
        elif st == 'testing':
            pend = self.unit_ids.filtered(lambda u: u.test_result == 'pending')
            fail = self.unit_ids.filtered(lambda u: u.test_result == 'fail')
            for u in fail:
                issues.append(('%s failed: %s' % (u.serial, u.fail_reason), False))
            if pend:
                issues.append(('%d units not tested' % len(pend), False))
            if self.tpi_required and not self.tpi_witnessed:
                issues.append(('Inspection by %s not witnessed' % (self.tpi_agency or 'third party'), False))
        elif st == 'released':
            if self.dispatch_short > 1:
                issues.append(('%s due before dispatch not received' % inr(self.dispatch_short), True))
            if not self.lr_number:
                issues.append(('LR number not entered', False))
            if self.export and not self.shipping_bill:
                issues.append(('Shipping bill not entered', False))
            if not self.export and not self.eway_bill:
                issues.append(('E-way bill not entered', False))
        elif st == 'dispatched':
            if not self.delivered_date:
                issues.append(('Delivery not confirmed', False))
            if self.install and not self.site_ready:
                issues.append(('Site not ready for commissioning', False))
        elif st == 'commissioning':
            open_checks = self.commissioning_check_ids.filtered(lambda c: not c.done)
            if open_checks:
                issues.append(('%d commissioning checks open' % len(open_checks), False))
            if not self.commissioning_date:
                issues.append(('Commissioning date not entered', False))
        return issues

    def _check_owner(self):
        group, dept = STAGE_OWNER[self.stage]
        if not self.env.su and not self.env.user.has_group(group) and not is_director(self.env):
            raise UserError(self.env._('Only %(d)s can move a works order out of %(s)s.', d=dept, s=STAGE_NAMES[self.stage]))

    def action_next_stage(self):
        for job in self:
            target = job._next_stage()
            if not target:
                raise UserError(self.env._('%s is already closed.', job.name))
            job._check_owner()
            issues = job._gate_issues(target)
            if issues:
                lines = '\n'.join('- %s%s' % (t, '' if o else ' (no override)') for t, o in issues)
                raise UserError(self.env._('%(j)s cannot move to %(s)s:\n%(l)s', j=job.name, s=STAGE_NAMES[target], l=lines))
            job._do_move(target)
        return True

    def _do_move(self, target):
        self.ensure_one()
        old = self.stage
        self.with_context(mp_stage_move=True).write({'stage': target, 'stage_date': fields.Date.context_today(self)})
        self.sudo()._on_enter(target, old)

    def action_override(self):
        self.ensure_one()
        if not is_director(self.env):
            raise UserError(self.env._('Only a Director can override a gate.'))
        target = self._next_stage()
        issues = self._gate_issues(target)
        if not issues:
            raise UserError(self.env._('Nothing is blocking this move. Use Move to next stage.'))
        hard = [t for t, o in issues if not o]
        if hard:
            raise UserError(self.env._('These points cannot be overridden:\n%s', '\n'.join('- ' + t for t in hard)))
        return {
            'type': 'ir.actions.act_window', 'res_model': 'mp.override.wizard', 'view_mode': 'form', 'target': 'new',
            'context': {'default_job_id': self.id, 'default_issues': '\n'.join(t for t, _o in issues)},
        }

    def _override_move(self, reason):
        self.ensure_one()
        target = self._next_stage()
        issues = self._gate_issues(target)
        if any(not o for _t, o in issues):
            raise UserError(self.env._('A point on this gate cannot be overridden.'))
        self.env['mp.gate.override'].sudo().create({
            'job_id': self.id, 'from_stage': self.stage, 'to_stage': target, 'reason': reason,
            'issues': '\n'.join(t for t, _o in issues), 'user_id': self.env.user.id,
        })
        self.message_post(body=self.env._('Gate overridden by %(u)s: %(r)s. Open points: %(i)s',
                                          u=self.env.user.name, r=reason, i='; '.join(t for t, _o in issues)))
        self._do_move(target)

    # ------------------------------------------------------------------ stage effects
    def _on_enter(self, target, old):
        today = fields.Date.context_today(self)
        if target == 'production' and not self.production_ids:
            self._create_productions()
        if target == 'dispatched':
            self.dispatch_date = self.dispatch_date or today
            self._deliver_and_invoice()
            self._create_assets()
        if target == 'commissioning' and self.commissioning_date:
            self._create_assets()
        if target == 'closed':
            self.closed_date = today
            if self.install and self.commissioning_date:
                self._create_assets()
            self.activity_ids.action_feedback(feedback='Works order closed')

    def _create_productions(self):
        Mo = self.env['mrp.production']
        for model in self.unit_ids.mapped('model_id'):
            qty = len(self.unit_ids.filtered(lambda u: u.model_id == model))
            bom = self.env['mrp.bom']._bom_find(model.product_id)[model.product_id]
            mo = Mo.create({'product_id': model.product_id.id, 'product_qty': qty, 'bom_id': bom.id,
                            'origin': self.name, 'mp_job_id': self.id, 'user_id': False})
            mo.action_confirm()

    def _deliver_and_invoice(self):
        order = self.sale_id
        for picking in order.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')):
            if picking.state == 'draft':
                picking.action_confirm()
            for move in picking.move_ids:
                move.quantity = move.product_uom_qty
                move.picked = True
            res = picking.with_context(skip_backorder=True, skip_sms=True, skip_immediate=True).button_validate()
            if isinstance(res, dict) and res.get('res_model'):
                wiz = self.env[res['res_model']].with_context(res.get('context', {})).create({})
                if hasattr(wiz, 'process'):
                    wiz.process()
        if order.invoice_status == 'to invoice':
            inv = order._create_invoices()
            inv.invoice_date = self.dispatch_date
            inv.action_post()
            self._reconcile_payments()

    def _create_assets(self):
        m_disp = int(param(self.env, 'warranty_months_dispatch'))
        m_comm = int(param(self.env, 'warranty_months_commissioning'))
        Asset = self.env['mp.asset']
        for unit in self.unit_ids:
            end = self.dispatch_date + relativedelta(months=m_disp) if self.dispatch_date else False
            if self.commissioning_date:
                c_end = self.commissioning_date + relativedelta(months=m_comm)
                end = min(end, c_end) if end else c_end
            vals = {'install_date': self.commissioning_date or self.dispatch_date, 'warranty_end': end}
            if unit.asset_id:
                unit.asset_id.write(vals)
            else:
                vals.update({'name': unit.serial, 'job_id': self.id, 'unit_id': unit.id, 'partner_id': self.partner_id.id,
                             'model_id': unit.model_id.id, 'site': self.partner_id.city})
                unit.asset_id = Asset.create(vals)

    # ------------------------------------------------------------------ buttons
    def action_create_rfqs(self):
        need(self.env, 'ochre_malharpumps.group_purchase_exec', 'raise purchase requests')
        made = self.env['purchase.order']
        for job in self:
            todo = job.material_ids.filtered(lambda m: m.source == 'buy' and not m.purchase_line_id)
            if not todo:
                continue
            for vendor in todo.mapped('vendor_id'):
                lines = todo.filtered(lambda m: m.vendor_id == vendor)
                po = self.env['purchase.order'].create({
                    'partner_id': vendor.id, 'origin': job.name, 'mp_job_id': job.id,
                    'order_line': [(0, 0, {'product_id': m.product_id.id, 'product_qty': m.qty}) for m in lines],
                })
                for m, pl in zip(lines, po.order_line):
                    m.purchase_line_id = pl
                made |= po
            missing = todo.filtered(lambda m: not m.vendor_id)
            if missing:
                raise UserError(self.env._('Set a vendor on: %s', ', '.join(missing.mapped('product_id.display_name'))))
        if not made:
            raise UserError(self.env._('Every material to buy already has a purchase order.'))
        return {'type': 'ir.actions.act_window', 'res_model': 'purchase.order', 'view_mode': 'list,form',
                'domain': [('id', 'in', made.ids)], 'name': self.env._('Requests for quotation')}

    def action_record_tpi(self):
        need(self.env, 'ochre_malharpumps.group_qc_exec', 'record an inspection')
        for job in self:
            if job.unit_ids.filtered(lambda u: u.test_result != 'pass'):
                raise UserError(self.env._('Every unit must pass the in-house test before the inspector witnesses it.'))
            job.write({'tpi_witnessed': True, 'tpi_date': job.tpi_date or fields.Date.context_today(self),
                       'tpi_by': job.tpi_by or job.tpi_agency})
        return True

    def action_receipt(self):
        self.ensure_one()
        need(self.env, 'ochre_malharpumps.group_acc_exec', 'record a customer receipt')
        ms = self.milestone_ids.filtered(lambda m: m.state != 'received')[:1]
        return {'type': 'ir.actions.act_window', 'res_model': 'mp.receipt.wizard', 'view_mode': 'form', 'target': 'new',
                'context': {'default_job_id': self.id, 'default_milestone_id': ms.id, 'default_amount': ms.balance}}

    def _record_receipt(self, milestone, amount, date, reference=False):
        self.ensure_one()
        journal = self.env['account.journal'].sudo().search([('type', '=', 'bank'), ('company_id', '=', self.company_id.id)], limit=1)
        pay = self.env['account.payment'].sudo().create({
            'payment_type': 'inbound', 'partner_type': 'customer', 'partner_id': self.partner_id.commercial_partner_id.id,
            'amount': amount, 'date': date, 'journal_id': journal.id, 'mp_milestone_id': milestone.id,
            'memo': '%s %s%s' % (self.name, milestone.name, (' UTR ' + reference) if reference else ''),
        })
        pay.action_post()
        milestone.sudo().write({'received_amount': milestone.received_amount + amount, 'received_date': date})
        self.message_post(body=self.env._('Receipt of %(a)s recorded against %(m)s by %(u)s.', a=inr(amount), m=milestone.name, u=self.env.user.name))
        self.sudo()._reconcile_payments()
        if self.stage == 'order' and self.advance_short <= 1:
            self.activity_ids.filtered(lambda a: 'advance' in (a.summary or '').lower()).action_feedback(feedback='Advance received')
        return pay

    def _reconcile_payments(self):
        for job in self:
            invoices = job.sale_id.invoice_ids.filtered(lambda m: m.state == 'posted' and m.move_type == 'out_invoice' and m.amount_residual > 0)
            if not invoices:
                continue
            pays = self.env['account.payment'].search([('mp_milestone_id.job_id', '=', job.id), ('state', 'in', ('in_process', 'paid'))])
            pay_lines = pays.move_id.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable' and not l.reconciled)
            inv_lines = invoices.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable' and not l.reconciled)
            for acc in (pay_lines | inv_lines).account_id:
                lines = (pay_lines | inv_lines).filtered(lambda l: l.account_id == acc)
                if lines.filtered(lambda l: l.balance > 0) and lines.filtered(lambda l: l.balance < 0):
                    lines.reconcile()

    def action_wasted_visit(self):
        need(self.env, 'ochre_malharpumps.group_service_exec', 'log a site visit')
        for job in self:
            job.write({'wasted_visits': job.wasted_visits + 1, 'wasted_cost': job.wasted_cost + 6500})
            job.message_post(body=self.env._('Site visit wasted: site not ready. Cost of the visit %s added.', inr(6500)))
        return True

    def action_open_invoices(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'view_mode': 'list,form',
                'domain': [('id', 'in', self.invoice_ids.ids)], 'name': self.env._('Invoices')}

    def action_open_productions(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mrp.production', 'view_mode': 'list,form',
                'domain': [('mp_job_id', '=', self.id)], 'name': self.env._('Manufacturing orders')}

    def action_open_purchases(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'purchase.order', 'view_mode': 'list,form',
                'domain': [('mp_job_id', '=', self.id)], 'name': self.env._('Purchase orders')}


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    mp_job_id = fields.Many2one('mp.job', string='Works order', index=True)


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    mp_long_lead = fields.Boolean('Long-lead item')
    mp_from_stock = fields.Boolean('Issued from stock (no order per job)')


class GateOverride(models.Model):
    _name = 'mp.gate.override'
    _description = 'Gate override by a Director'
    _order = 'id desc'

    job_id = fields.Many2one('mp.job', required=True, ondelete='cascade', index=True)
    from_stage = fields.Selection(STAGES)
    to_stage = fields.Selection(STAGES)
    reason = fields.Text(required=True)
    issues = fields.Text('Open points at override')
    user_id = fields.Many2one('res.users', default=lambda s: s.env.user)
    date = fields.Datetime(default=fields.Datetime.now)
