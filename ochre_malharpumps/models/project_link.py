"""Project, sales order, purchase order and manufacturing order tied together.

Confirming a pump quotation opens one works order, one project and the manufacturing orders.
Everything bought or made for the order carries the same project, so cost and progress are read in one place.
"""
from datetime import datetime, time, timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import STAGE_KEYS, STAGE_NAMES, STAGE_OWNER, STAGES, inr, param

MAIN_STAGES = ['order', 'design', 'material', 'production', 'testing', 'released', 'dispatched']
BEFORE_PRODUCTION = ('order', 'design', 'material')


def stage_bar(stage, late=False):
    """Seven stage strip shown on the manufacturing order, project and sales order."""
    if not stage:
        return False
    pos = STAGE_KEYS.index(stage)
    out = []
    for i, key in enumerate(MAIN_STAGES):
        if i < pos or stage == 'closed' or (key == 'dispatched' and pos >= STAGE_KEYS.index('dispatched')):
            cls, mark = 'mp_done', '\u2713 '
        elif i == pos:
            cls, mark = 'mp_now mp_late' if late else 'mp_now', ''
        else:
            cls, mark = 'mp_todo', ''
        out.append(Markup('<div class="mp_step %s"><span class="mp_no">%s</span>%s%s</div>') % (cls, i + 1, mark, STAGE_NAMES[key]))
    if stage in ('commissioning', 'closed'):
        out.append(Markup('<div class="mp_step mp_now">%s</div>') % STAGE_NAMES[stage])
    return Markup('<div class="mp_stagebar">%s</div>') % Markup('').join(out)


class MpJob(models.Model):
    _inherit = 'mp.job'

    project_id = fields.Many2one('project.project', string='Project', readonly=True, copy=False, index=True, ondelete='set null')
    qc_check_ids = fields.One2many('mp.job.check', 'job_id', domain=[('kind', '=', 'qc')], string='Final QC checklist')
    production_count = fields.Integer(compute='_compute_links')
    purchase_count = fields.Integer(compute='_compute_links')
    stage_bar = fields.Html(compute='_compute_stage_bar', sanitize=False)

    # cost sheet
    planned_material = fields.Monetary('Material, as per BOM', compute='_compute_cost')
    planned_machine = fields.Monetary('Machine and labour, as planned', compute='_compute_cost')
    planned_jobwork = fields.Monetary('Job work, as quoted', compute='_compute_cost')
    planned_testing = fields.Monetary('Testing, as quoted', compute='_compute_cost')
    planned_cost = fields.Monetary('Quoted cost', compute='_compute_cost')
    actual_purchase = fields.Monetary('Purchased for this project', compute='_compute_cost')
    actual_stock = fields.Monetary('Issued from stock', compute='_compute_cost')
    actual_machine = fields.Monetary('Machine and labour, actual', compute='_compute_cost')
    actual_jobwork = fields.Monetary('Job work and casting loss', compute='_compute_cost')
    actual_testing = fields.Monetary('Testing, with retests', compute='_compute_cost')
    other_cost = fields.Monetary('Transport, inspection and other', tracking=True)
    actual_cost = fields.Monetary('Cost to date', compute='_compute_cost')
    open_purchase = fields.Monetary('Still to be ordered', compute='_compute_cost')
    expected_cost = fields.Monetary('Expected final cost', compute='_compute_cost')
    expected_margin = fields.Monetary('Expected margin', compute='_compute_cost')
    expected_margin_pct = fields.Float('Expected margin (%)', compute='_compute_cost', digits=(6, 1))
    quoted_margin_pct = fields.Float('Quoted margin (%)', compute='_compute_cost', digits=(6, 1))
    erosion_points = fields.Float('Margin lost (points)', compute='_compute_cost', digits=(6, 1))
    erosion_reason = fields.Char('Where it went', compute='_compute_cost')
    quoted_per_pump = fields.Monetary('Quoted cost per pump', compute='_compute_cost')
    expected_per_pump = fields.Monetary('Expected cost per pump', compute='_compute_cost')

    def _compute_links(self):
        for job in self:
            rec = job.sudo()
            job.production_count = len(rec.production_ids)
            job.purchase_count = len(rec.purchase_ids)

    def _compute_stage_bar(self):
        for job in self:
            job.stage_bar = stage_bar(job.stage, job.delay_days > 0)

    @api.depends('material_ids.qty', 'purchase_ids.amount_untaxed', 'other_cost', 'wasted_cost', 'value', 'jobwork_ids.cost', 'jobwork_ids.scrap_loss')
    def _compute_cost(self):
        test_cost = param(self.env, 'test_cost')
        for job in self:
            rec = job.sudo()
            mats = rec.material_ids
            bought = mats.filtered(lambda m: m.source == 'buy')
            stock = mats - bought
            wos = rec.production_ids.workorder_ids.filtered(lambda w: w.state != 'cancel')
            rate = {w: (w.costs_hour or w.workcenter_id.costs_hour) / 60.0 for w in wos}
            job.planned_material = sum(m.qty * m.product_id.standard_price for m in mats)
            job.planned_machine = sum(w.duration_expected * rate[w] for w in wos)
            job.planned_jobwork = sum(m.qty * m.product_id.mp_jobwork_rate for m in mats)
            # a small meter is not charged like a pump: at most 3% of its price
            per_test = {u: min(test_cost, 0.03 * u.model_id.product_id.lst_price) for u in rec.unit_ids}
            job.planned_testing = sum(per_test.values())
            job.planned_cost = job.planned_material + job.planned_machine + job.planned_jobwork + job.planned_testing

            confirmed = rec.purchase_ids.filtered(lambda p: p.state == 'purchase')
            job.actual_purchase = sum(confirmed.mapped('amount_untaxed'))
            issued = rec.stage not in BEFORE_PRODUCTION
            stock_value = sum(m.qty * m.product_id.standard_price for m in stock)
            job.actual_stock = stock_value if issued else 0.0
            job.actual_machine = sum(w.duration * rate[w] for w in wos)
            challans = rec.jobwork_ids.filtered(lambda w: w.state != 'draft')
            job.actual_jobwork = sum(challans.mapped('cost')) + sum(challans.mapped('scrap_loss'))
            job.actual_testing = sum(u.attempts * c for u, c in per_test.items())
            other = rec.other_cost + rec.wasted_cost
            job.actual_cost = job.actual_purchase + job.actual_stock + job.actual_machine + job.actual_jobwork + job.actual_testing + other

            # what is still to come
            job.open_purchase = sum(max(m.qty - m.ordered_qty, 0.0) * (m.unit_cost or m.product_id.standard_price) for m in bought)
            left_machine = sum(max(w.duration_expected - w.duration, 0.0) * rate[w] for w in wos if w.state != 'done')
            sent = {}
            for w in challans:
                sent[w.product_id] = sent.get(w.product_id, 0) + w.qty_sent
            left_jobwork = sum(w.qty_out * w.rate for w in challans)
            if rec.stage in BEFORE_PRODUCTION:
                left_jobwork += sum(max(m.qty - sent.get(m.product_id, 0), 0) * m.product_id.mp_jobwork_rate for m in mats)
            left_testing = sum(c for u, c in per_test.items() if u.test_result != 'pass') if rec.stage in BEFORE_PRODUCTION + ('production', 'testing') else 0.0
            job.expected_cost = (job.actual_cost + job.open_purchase + left_machine + left_jobwork + left_testing
                                 + (0.0 if issued else stock_value))
            job.expected_margin = rec.value - job.expected_cost
            job.expected_margin_pct = job.expected_margin / rec.value * 100.0 if rec.value else 0.0
            job.quoted_margin_pct = (rec.value - job.planned_cost) / rec.value * 100.0 if rec.value else 0.0
            job.erosion_points = job.quoted_margin_pct - job.expected_margin_pct
            pumps = len(rec.unit_ids) or 1
            job.quoted_per_pump = job.planned_cost / pumps
            job.expected_per_pump = job.expected_cost / pumps
            over = [
                ('material', job.actual_purchase + job.open_purchase + stock_value - job.planned_material),
                ('machining', job.actual_machine + left_machine - job.planned_machine),
                ('job work and casting loss', job.actual_jobwork + left_jobwork - job.planned_jobwork),
                ('testing', job.actual_testing + left_testing - job.planned_testing),
                ('transport, visits and other', other)]
            over = sorted([o for o in over if o[1] > 1], key=lambda o: -o[1])
            job.erosion_reason = ', '.join('%s %s over' % (n, inr(v)) for n, v in over[:3]) if over else False

    # ------------------------------------------------------------------ open project and manufacturing orders
    @api.model
    def _create_from_order(self, order):
        job = super()._create_from_order(order)
        job.sudo()._link_project()
        job.sudo()._create_productions()
        return job

    def _stage_user(self, stage):
        """Person who owns a stage: the salesperson for the order, otherwise the head of the department."""
        self.ensure_one()
        if stage == 'order' and self.user_id:
            return self.user_id
        # the head who does the work of the stage, not the one who receives the order next
        xmlid = {'released': 'ochre_malharpumps.group_qc_exec', 'dispatched': 'ochre_malharpumps.group_purchase_exec'}.get(
            stage, STAGE_OWNER.get(stage, (False,))[0])
        if not xmlid:
            return self.env['res.users']
        head = self.env.ref(xmlid.replace('_exec', '_head'), raise_if_not_found=False)
        director = self.env.ref('ochre_malharpumps.group_director')
        users = head.sudo().user_ids.filtered(lambda u: u.active and director not in u.group_ids) if head else self.env['res.users']
        return users[:1]

    def _project_stage(self, key):
        return self.env.ref('ochre_malharpumps.project_stage_%s' % key, raise_if_not_found=False)

    def _link_project(self):
        """One project per works order, with one task per stage. Safe to run again."""
        Project = self.env['project.project'].sudo().with_context(mail_create_nosubscribe=True, mp_stage_move=True)
        types = [self.env.ref('ochre_malharpumps.task_type_%s' % k) for k in ('todo', 'progress', 'done')]
        for job in self.sudo():
            if not job.project_id:
                start = job.order_date or fields.Date.context_today(job)
                end = max(job.promised_date or start, start)
                job.project_id = Project.create({
                    'name': '%s %s' % (job.name, job.partner_id.name),
                    'partner_id': job.partner_id.id,
                    'company_id': job.company_id.id,
                    'user_id': job.user_id.id,
                    'date_start': start, 'date': end,
                    'allow_billable': True,
                    'privacy_visibility': 'employees',
                    'type_ids': [(6, 0, [t.id for t in types])],
                    'mp_job_id': job.id,
                    'reinvoiced_sale_order_id': job.sale_id.id,
                })
                keys = MAIN_STAGES + (['commissioning'] if job.install else [])
                span = (end - start).days
                self.env['project.task'].sudo().with_context(mail_create_nosubscribe=True, mail_notrack=True, mail_auto_subscribe_no_notify=True).create([{
                    'name': STAGE_NAMES[k], 'project_id': job.project_id.id, 'mp_stage': k, 'sequence': (i + 1) * 10,
                    'user_ids': [(6, 0, job._stage_user(k).ids)], 'stage_id': types[0].id, 'partner_id': job.partner_id.id,
                    'date_deadline': datetime.combine(start + timedelta(days=round(span * min(i + 1, 7) / 7.0)), time(12, 30)),
                } for i, k in enumerate(keys)])
            project = job.project_id
            if not job.sale_id.project_id:
                job.sale_id.with_context(mp_no_revision=True).project_id = project
            job.production_ids.filtered(lambda m: not m.project_id).write({'project_id': project.id})
            job.purchase_ids.filtered(lambda p: not p.project_id).write({'project_id': project.id})
            job._sync_project()

    def _sync_project(self):
        """Project stage and stage tasks follow the works order."""
        done, now, todo = (self.env.ref('ochre_malharpumps.task_type_%s' % k) for k in ('done', 'progress', 'todo'))
        for job in self.sudo().filtered('project_id'):
            project = job.project_id.with_context(mp_stage_move=True)
            stage = job._project_stage(job.stage)
            if stage and project.stage_id != stage:
                project.stage_id = stage
            pos = STAGE_KEYS.index(job.stage)
            for task in project.with_context(active_test=False).tasks.filtered('mp_stage'):
                k = STAGE_KEYS.index(task.mp_stage)
                if k < pos or (task.mp_stage == 'dispatched' and pos >= k):
                    vals = {'stage_id': done.id, 'state': '1_done'}
                elif k == pos:
                    vals = {'stage_id': now.id, 'state': '01_in_progress'}
                else:
                    vals = {'stage_id': todo.id, 'state': '01_in_progress'}
                if task.stage_id.id != vals['stage_id'] or task.state != vals['state']:
                    task.with_context(mail_notrack=True, mail_auto_subscribe_no_notify=True).write(vals)

    def _do_move(self, target):
        res = super()._do_move(target)
        self._sync_project()
        return res

    def _create_productions(self):
        """Manufacturing orders with their job cards. Opened with the order; machines start only after material planning."""
        Mo = self.env['mrp.production'].sudo()
        for job in self.sudo():
            for model in job.unit_ids.mapped('model_id'):
                units = job.unit_ids.filtered(lambda u: u.model_id == model)
                if units.mp_production_id:
                    continue
                bom = self.env['mrp.bom']._bom_find(model.product_id)[model.product_id]
                today = fields.Date.context_today(job)
                start = max((job.promised_date or today) - timedelta(days=12), today)
                mo = Mo.create({
                    'product_id': model.product_id.id, 'product_qty': len(units), 'bom_id': bom.id,
                    'origin': '%s, %s' % (job.sale_id.name, job.name), 'mp_job_id': job.id, 'project_id': job.project_id.id,
                    'date_start': datetime.combine(start, time(3, 30)),
                    'date_deadline': datetime.combine(job.promised_date or start, time(12, 30)),
                    'reference_ids': [(6, 0, job.sale_id.stock_reference_ids.ids)],
                    'user_id': job._stage_user('production').id,
                })
                mo.project_id = job.project_id
                mo.action_confirm()
                units.mp_production_id = mo

    # ------------------------------------------------------------------ buttons
    def action_open_project(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'project.project', 'view_mode': 'form', 'res_id': self.project_id.id}

    def action_open_sale(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'view_mode': 'form', 'res_id': self.sale_id.id}

    def action_open_workorders(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mrp.workorder', 'view_mode': 'list,form', 'name': self.env._('Job cards'),
                'views': [(self.env.ref('ochre_malharpumps.view_mp_jobcard_list').id, 'list'), (False, 'form')],
                'domain': [('mp_job_id', '=', self.id)]}

    def action_open_productions(self):
        action = super().action_open_productions()
        if len(self.production_ids) == 1:
            action.update({'view_mode': 'form', 'res_id': self.production_ids.id})
        return action

    def action_open_purchases(self):
        action = super().action_open_purchases()
        action['context'] = {'default_project_id': self.project_id.id}
        return action

    def action_print_job_cards(self):
        return self.env.ref('ochre_malharpumps.action_report_job_card').report_action(self.sudo().production_ids)


class JobUnit(models.Model):
    _inherit = 'mp.job.unit'

    mp_production_id = fields.Many2one('mrp.production', string='Manufacturing order', readonly=True, index=True, ondelete='set null')


class JobDocument(models.Model):
    _inherit = 'mp.job.document'

    def action_view_file(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'target': 'new',
                'url': '/web/content/mp.job.document/%d/attachment?filename=%s' % (self.id, self.attachment_name or 'drawing.pdf')}


class JobMaterial(models.Model):
    _inherit = 'mp.job.material'

    project_id = fields.Many2one(related='job_id.project_id', store=True, string='Project')


class ProjectProject(models.Model):
    _inherit = 'project.project'

    # pump order stages come first on the board; a project opened by hand still starts in To Do
    stage_id = fields.Many2one(default=lambda self: self.env.ref('project.project_project_stage_0', raise_if_not_found=False)
                               or self._default_stage_id())
    mp_job_id = fields.Many2one('mp.job', string='Works order', readonly=True, copy=False, index=True, ondelete='set null')
    mp_sale_id = fields.Many2one(related='mp_job_id.sale_id', string='Sales order')
    mp_summary = fields.Char(related='mp_job_id.summary', string='Pumps')
    mp_blocker = fields.Char(related='mp_job_id.blocker', string='What is stopping it')
    mp_delay_days = fields.Integer(related='mp_job_id.delay_days', string='Days late')
    mp_stage_bar = fields.Html(related='mp_job_id.stage_bar')
    mp_currency_id = fields.Many2one(related='mp_job_id.currency_id', string='Order currency')
    mp_purchase_ids = fields.One2many('purchase.order', 'project_id', string='Purchase orders')
    mp_production_ids = fields.One2many('mrp.production', 'project_id', string='Manufacturing orders')
    mp_material_ids = fields.One2many(related='mp_job_id.material_ids', string='Materials')
    mp_value = fields.Monetary(related='mp_job_id.value', string='Order value', currency_field='mp_currency_id')
    mp_planned_material = fields.Monetary(related='mp_job_id.planned_material', currency_field='mp_currency_id')
    mp_planned_machine = fields.Monetary(related='mp_job_id.planned_machine', currency_field='mp_currency_id')
    mp_planned_jobwork = fields.Monetary(related='mp_job_id.planned_jobwork', currency_field='mp_currency_id')
    mp_planned_testing = fields.Monetary(related='mp_job_id.planned_testing', currency_field='mp_currency_id')
    mp_planned_cost = fields.Monetary(related='mp_job_id.planned_cost', currency_field='mp_currency_id')
    mp_actual_jobwork = fields.Monetary(related='mp_job_id.actual_jobwork', currency_field='mp_currency_id')
    mp_actual_testing = fields.Monetary(related='mp_job_id.actual_testing', currency_field='mp_currency_id')
    mp_quoted_margin_pct = fields.Float(related='mp_job_id.quoted_margin_pct')
    mp_erosion_points = fields.Float(related='mp_job_id.erosion_points')
    mp_erosion_reason = fields.Char(related='mp_job_id.erosion_reason')
    mp_quoted_per_pump = fields.Monetary(related='mp_job_id.quoted_per_pump', currency_field='mp_currency_id')
    mp_expected_per_pump = fields.Monetary(related='mp_job_id.expected_per_pump', currency_field='mp_currency_id')
    mp_forecast_date = fields.Date(related='mp_job_id.forecast_date')
    mp_slip_days = fields.Integer(related='mp_job_id.slip_days')
    mp_forecast_reason = fields.Char(related='mp_job_id.forecast_reason')
    mp_actual_purchase = fields.Monetary(related='mp_job_id.actual_purchase', currency_field='mp_currency_id')
    mp_actual_stock = fields.Monetary(related='mp_job_id.actual_stock', currency_field='mp_currency_id')
    mp_actual_machine = fields.Monetary(related='mp_job_id.actual_machine', currency_field='mp_currency_id')
    mp_other_cost = fields.Monetary(related='mp_job_id.other_cost', currency_field='mp_currency_id')
    mp_actual_cost = fields.Monetary(related='mp_job_id.actual_cost', currency_field='mp_currency_id')
    mp_open_purchase = fields.Monetary(related='mp_job_id.open_purchase', currency_field='mp_currency_id')
    mp_expected_cost = fields.Monetary(related='mp_job_id.expected_cost', currency_field='mp_currency_id')
    mp_expected_margin = fields.Monetary(related='mp_job_id.expected_margin', currency_field='mp_currency_id')
    mp_expected_margin_pct = fields.Float(related='mp_job_id.expected_margin_pct')

    def write(self, vals):
        if 'stage_id' in vals and not self.env.context.get('mp_stage_move'):
            linked = self.filtered(lambda p: p.sudo().mp_job_id and p.sudo().stage_id.id != vals['stage_id'])
            if linked:
                raise UserError(self.env._('%s follows its works order. Use Move to next stage on the manufacturing order.', linked[0].name))
        return super().write(vals)

    def action_mp_open_job(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mp.job', 'view_mode': 'form', 'res_id': self.mp_job_id.id}


class ProjectTask(models.Model):
    _inherit = 'project.task'

    mp_stage = fields.Selection(STAGES, string='Order stage', readonly=True)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    mp_stage = fields.Selection(related='mp_job_id.stage', string='Order stage')

    @api.model_create_multi
    def create(self, vals_list):
        """A purchase raised from the project lands on the works order, and the other way round."""
        for vals in vals_list:
            if vals.get('project_id') and not vals.get('mp_job_id'):
                vals['mp_job_id'] = self.env['project.project'].sudo().browse(vals['project_id']).mp_job_id.id
            elif vals.get('mp_job_id') and not vals.get('project_id'):
                vals['project_id'] = self.env['mp.job'].sudo().browse(vals['mp_job_id']).project_id.id
        return super().create(vals_list)

    def write(self, vals):
        if 'project_id' in vals and 'mp_job_id' not in vals:
            vals = dict(vals, mp_job_id=self.env['project.project'].sudo().browse(vals['project_id'] or 0).mp_job_id.id)
        return super().write(vals)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    mp_job_id = fields.Many2one('mp.job', compute='_compute_mp_job_id', string='Works order')
    mp_stage = fields.Selection(STAGES, compute='_compute_mp_job_id', string='Production stage')
    mp_stage_bar = fields.Html(compute='_compute_mp_job_id', sanitize=False)
    mp_blocker = fields.Char(compute='_compute_mp_job_id', string='What is stopping it')
    mp_purchase_count = fields.Integer(compute='_compute_mp_job_id')
    mp_mo_count = fields.Integer(compute='_compute_mp_job_id')

    @api.depends('mp_job_ids.stage')
    def _compute_mp_job_id(self):
        for order in self:
            job = order.sudo().mp_job_ids[:1]
            order.mp_job_id = job
            order.mp_stage = job.stage
            order.mp_stage_bar = job.stage_bar
            order.mp_blocker = job.blocker
            order.mp_purchase_count = job.purchase_count
            order.mp_mo_count = job.production_count

    def action_mp_open_purchases(self):
        return self.mp_job_id.action_open_purchases()

    def action_mp_open_productions(self):
        return self.mp_job_id.action_open_productions()


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    mp_stage = fields.Selection(related='mp_job_id.stage', store=True, string='Order stage', group_expand='_mp_expand_stage')
    mp_stage_bar = fields.Html(related='mp_job_id.stage_bar')
    mp_sale_id = fields.Many2one(related='mp_job_id.sale_id', store=True, string='Sales order')
    mp_partner_id = fields.Many2one(related='mp_job_id.partner_id', store=True, string='Customer')
    mp_promised_date = fields.Date(related='mp_job_id.promised_date', string='Promised dispatch')
    mp_delay_days = fields.Integer(related='mp_job_id.delay_days', string='Days late')
    mp_blocker = fields.Char(related='mp_job_id.blocker', string='What is stopping it')
    mp_next_stage_name = fields.Char(related='mp_job_id.next_stage_name', string='Next stage')
    mp_tpi_required = fields.Boolean(related='mp_job_id.tpi_required', string='Inspection required')
    mp_tpi_witnessed = fields.Boolean(related='mp_job_id.tpi_witnessed', string='Inspected')
    mp_tpi_agency = fields.Char(related='mp_job_id.tpi_agency', string='Agency')
    mp_tpi_date = fields.Date(related='mp_job_id.tpi_date', string='Inspected on')
    mp_unit_ids = fields.One2many('mp.job.unit', 'mp_production_id', string='Units and tests')
    mp_document_ids = fields.One2many(related='mp_job_id.document_ids', string='Order drawings')
    mp_material_ids = fields.One2many(related='mp_job_id.material_ids', string='Order materials')
    mp_production_check_ids = fields.One2many(related='mp_job_id.production_check_ids', string='Shop checklist')
    mp_qc_check_ids = fields.One2many(related='mp_job_id.qc_check_ids', string='Final QC')
    mp_export = fields.Boolean(related='mp_job_id.export', string='Export order')
    mp_lr_number = fields.Char(related='mp_job_id.lr_number', readonly=False, string='LR no.')
    mp_transporter = fields.Char(related='mp_job_id.transporter', readonly=False, string='Transporter name')
    mp_vehicle_no = fields.Char(related='mp_job_id.vehicle_no', readonly=False, string='Vehicle no.')
    mp_eway_bill = fields.Char(related='mp_job_id.eway_bill', readonly=False, string='E-way bill no.')
    mp_shipping_bill = fields.Char(related='mp_job_id.shipping_bill', readonly=False, string='Shipping bill no.')
    mp_dispatch_date = fields.Date(related='mp_job_id.dispatch_date', string='Dispatched on')
    mp_purchase_count = fields.Integer(related='mp_job_id.purchase_count', string='Project purchases')

    @api.model
    def _mp_expand_stage(self, stages, domain):
        return MAIN_STAGES

    def _mp_check_stage(self):
        """Machines stay idle until advance, drawings and material are cleared."""
        for mo in self.sudo():
            job = mo.mp_job_id
            if job and job.stage in BEFORE_PRODUCTION:
                raise UserError(self.env._(
                    '%(mo)s cannot start. The order is still in %(stage)s.\n%(why)s', mo=mo.name, stage=STAGE_NAMES[job.stage],
                    why=job.blocker or self.env._('Move it to Production first.')))

    def action_start(self):
        self._mp_check_stage()
        return super().action_start()

    def button_mark_done(self):
        self._mp_check_stage()
        return super().button_mark_done()

    def action_mp_next_stage(self):
        self.mp_job_id.action_next_stage()
        return True

    def action_mp_override(self):
        self.ensure_one()
        return self.mp_job_id.action_override()

    def action_mp_create_rfqs(self):
        return self.mp_job_id.action_create_rfqs()

    def action_mp_record_tpi(self):
        return self.mp_job_id.action_record_tpi()

    def action_mp_open_job(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mp.job', 'view_mode': 'form', 'res_id': self.mp_job_id.id}

    def action_mp_open_sale(self):
        self.ensure_one()
        return self.mp_job_id.action_open_sale()

    def action_mp_open_purchases(self):
        self.ensure_one()
        return self.mp_job_id.action_open_purchases()


class MrpWorkorder(models.Model):
    _inherit = 'mrp.workorder'

    mp_project_id = fields.Many2one(related='production_id.project_id', store=True, string='Project')
    mp_job_id = fields.Many2one(related='production_id.mp_job_id', store=True, string='Works order')
    mp_partner_id = fields.Many2one(related='production_id.mp_partner_id', store=True, string='Customer')
    mp_operator_id = fields.Many2one('hr.employee', string='Operator')
    mp_variance = fields.Float('Over planned (min)', compute='_compute_mp_time', store=True)
    mp_machine_cost = fields.Float('Machine cost', compute='_compute_mp_time', store=True)

    @api.depends('duration', 'duration_expected', 'state', 'costs_hour', 'workcenter_id.costs_hour')
    def _compute_mp_time(self):
        for wo in self:
            wo.mp_variance = max(wo.duration - wo.duration_expected, 0.0)
            wo.mp_machine_cost = wo.duration / 60.0 * (wo.costs_hour or wo.workcenter_id.costs_hour)

    def button_start(self, *args, **kwargs):
        self.production_id._mp_check_stage()
        return super().button_start(*args, **kwargs)

    def action_mp_print_card(self):
        return self.env.ref('ochre_malharpumps.action_report_job_card').report_action(self.production_id)
