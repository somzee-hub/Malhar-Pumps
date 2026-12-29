from datetime import timedelta

from odoo import api, fields, models

from .common import STAGES, is_director, lakh, param


class MpDashboard(models.AbstractModel):
    _name = 'mp.dashboard'
    _description = 'Malhar Pumps cockpit'

    def _can(self, model):
        return self.env[model].has_access('read')

    @api.model
    def get_data(self):
        env = self.env
        today = fields.Date.context_today(self)
        u = env.user
        money = is_director(env) or u.has_group('ochre_malharpumps.group_acc_exec') or any(
            u.has_group('ochre_malharpumps.group_%s_head' % d) for d in ('sales', 'prod', 'purchase', 'service'))

        def tile(label, count, ids, model, amount=None, tone='', note=''):
            return {'label': label, 'count': count, 'amount': lakh(amount) if (amount is not None and money) else '',
                    'model': model, 'ids': list(ids), 'tone': tone, 'note': note}

        rows = []
        Job = env['mp.job']
        jobs = Job.search([('stage', '!=', 'closed')]) if self._can('mp.job') else Job
        live_pre = jobs.filtered(lambda j: j.stage not in ('dispatched', 'commissioning'))

        # Sales
        sales = []
        if self._can('crm.lead'):
            leads = env['crm.lead'].search([('type', '=', 'opportunity'), ('stage_id.is_won', '=', False)])
            sales.append(tile('Open enquiries', len(leads), leads.ids, 'crm.lead', sum(leads.mapped('expected_revenue'))))
        if self._can('sale.order'):
            quotes = env['sale.order'].search([('state', 'in', ('draft', 'sent'))])
            below = quotes.filtered(lambda o: o.mp_below_floor and not o.mp_margin_approved)
            sales.append(tile('Quotes below margin floor', len(below), below.ids, 'sale.order', sum(below.mapped('amount_untaxed')),
                              'red' if below else ''))
            month = env['sale.order'].search([('state', '=', 'sale'), ('date_order', '>=', today.replace(day=1))])
            sales.append(tile('Orders this month', len(month), month.ids, 'sale.order', sum(month.mapped('amount_untaxed'))))
        sales.append(tile('Order book (not dispatched)', len(live_pre), live_pre.ids, 'mp.job', sum(live_pre.mapped('value'))))
        rows.append({'title': 'Sales', 'tiles': sales})

        # Execution
        stuck = jobs.filtered(lambda j: j.blocker)
        late = live_pre.filtered(lambda j: j.delay_days > 0)
        ex = [tile('Live works orders', len(jobs), jobs.ids, 'mp.job', sum(jobs.mapped('value'))),
              tile('Stuck at a gate', len(stuck), stuck.ids, 'mp.job', None, 'amber' if stuck else ''),
              tile('Past promised date', len(late), late.ids, 'mp.job', sum(late.mapped('value')), 'red' if late else '')]
        if self._can('mp.job.document'):
            docs = env['mp.job.document'].search([('state', '=', 'submitted')]).filtered('late')
            ex.append(tile('Drawings with customer too long', len(docs), docs.ids, 'mp.job.document', None, 'amber' if docs else ''))
        if self._can('mp.job.material'):
            mats = env['mp.job.material'].search([('job_id.stage', 'in', ('material', 'production')), ('source', '=', 'buy')]).filtered(lambda m: m.status == 'late')
            ex.append(tile('Materials late', len(mats), mats.ids, 'mp.job.material', None, 'red' if mats else ''))
        if self._can('mp.job.unit'):
            fails = env['mp.job.unit'].search([('test_result', '=', 'fail'), ('job_id.stage', '=', 'testing')])
            ex.append(tile('Units failed test', len(fails), fails.ids, 'mp.job.unit', None, 'red' if fails else ''))
        rows.append({'title': 'Execution', 'tiles': ex})

        # Ahead
        P = env['mp.predict']
        slip = live_pre.filtered(lambda j: j.slip_days > 0)
        ahead = [tile('Will miss the date', len(slip), slip.ids, 'mp.job', sum(slip.mapped('value')), 'red' if slip else '')]
        if self._can('mp.job.material'):
            short = P._shortages()
            ahead.append(tile('Parts short for the line', len(short), [r['mat'].id for r in short], 'mp.job.material', None, 'red' if short else ''))
        if money:
            limit = param(env, 'erosion_points')
            ero = live_pre.filtered(lambda j: j.erosion_points >= limit)
            ahead.append(tile('Losing margin', len(ero), ero.ids, 'mp.job', sum(j.expected_cost - j.planned_cost for j in ero), 'red' if ero else ''))
        if self._can('mrp.workorder'):
            risky = [r['wo'].id for r in P._scrap_list()[0] if r['pct'] >= 8]
            ahead.append(tile('Job cards with scrap risk', len(risky), risky, 'mrp.workorder', None, 'amber' if risky else ''))
        if self._can('mp.jobwork'):
            out = env['mp.jobwork'].search([('overdue_days', '>', 0)])
            ahead.append(tile('Job work overdue', len(out), out.ids, 'mp.jobwork', None, 'red' if out else ''))
        if self._can('mp.job.material'):
            stuck_stock = [r for r in P._stock() if r['state'] in ('dead', 'slow')]
            ahead.append(tile('Dead and slow items', len(stuck_stock), [r['product'].id for r in stuck_stock], 'product.product', sum(r['locked'] for r in stuck_stock), 'amber' if stuck_stock else ''))
        rows.append({'title': 'Ahead', 'tiles': ahead})

        # Cash blocked
        if money:
            adv = jobs.filtered(lambda j: j.stage == 'order' and j.advance_short > 1)
            ready = jobs.filtered(lambda j: j.stage == 'released' and j.dispatch_short > 1)
            cash = [tile('Advance not received', len(adv), adv.ids, 'mp.job', sum(adv.mapped('advance_short')), 'amber' if adv else ''),
                    tile('Ready, waiting for payment', len(ready), ready.ids, 'mp.job', sum(ready.mapped('dispatch_short')), 'red' if ready else '')]
            if self._can('account.move'):
                inv = env['account.move'].search([('move_type', '=', 'out_invoice'), ('state', '=', 'posted'),
                                                  ('payment_state', 'in', ('not_paid', 'partial')), ('invoice_date_due', '<', today)])
                cash.append(tile('Invoices overdue', len(inv), inv.ids, 'account.move', sum(inv.mapped('amount_residual')), 'red' if inv else ''))
            ret = jobs.filtered(lambda j: j.stage in ('dispatched', 'commissioning'))
            held = sum(m.balance for j in ret for m in j.milestone_ids if m.kind == 'commissioning')
            cash.append(tile('Held till commissioning', len(ret.filtered(lambda j: j.install)), ret.filtered(lambda j: j.install).ids, 'mp.job', held))
            rows.append({'title': 'Cash blocked', 'tiles': cash})

        # Service
        sv = []
        if self._can('mp.ticket'):
            open_t = env['mp.ticket'].search([('state', 'not in', ('resolved', 'closed'))])
            sla = open_t.filtered('past_sla')
            sv += [tile('Open service tickets', len(open_t), open_t.ids, 'mp.ticket'),
                   tile('Past SLA', len(sla), sla.ids, 'mp.ticket', None, 'red' if sla else '')]
        if self._can('mp.asset'):
            soon = env['mp.asset'].search([('warranty_end', '>=', today), ('warranty_end', '<=', today + timedelta(days=30)), ('amc_id', '=', False)])
            sv.append(tile('Warranty ending in 30 days', len(soon), soon.ids, 'mp.asset', None, 'amber' if soon else ''))
        if self._can('mp.amc'):
            ren = env['mp.amc'].search([('state', '=', 'running'), ('date_end', '<=', today + timedelta(days=60))])
            sv.append(tile('AMC renewals due', len(ren), ren.ids, 'mp.amc', sum(ren.mapped('value'))))
        if self._can('mp.gate.override'):
            ov = env['mp.gate.override'].search([('date', '>=', fields.Datetime.now() - timedelta(days=365))])
            sv.append(tile('Gate overrides this year', len(ov), ov.ids, 'mp.gate.override'))
        rows.append({'title': 'Service and control', 'tiles': sv})

        funnel = []
        for key, label in STAGES:
            js = jobs.filtered(lambda j: j.stage == key)
            if key == 'closed':
                continue
            funnel.append({'label': label, 'count': len(js), 'amount': lakh(sum(js.mapped('value'))) if money else '', 'ids': js.ids})

        worst = sorted(jobs, key=lambda j: (-j.delay_days, -j.days_in_stage))[:8]
        worst_rows = [{'id': j.id, 'name': j.name, 'partner': j.partner_id.name, 'stage': dict(STAGES)[j.stage],
                       'delay': j.delay_days, 'days': j.days_in_stage, 'blocker': j.blocker or 'Moving',
                       'value': lakh(j.value) if money else ''} for j in worst]
        return {'rows': rows, 'funnel': funnel, 'worst': worst_rows, 'user': u.name,
                'company': env.company.name, 'today': fields.Date.to_string(today), 'money': money}
