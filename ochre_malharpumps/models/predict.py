"""Forecasts from the factory's own records. Plain arithmetic, so every number can be explained.

Delivery: usual days per stage (median of past orders), open purchases with each vendor's usual delay, and machine hours left.
Material: need date of each part against stock and expected arrival.
Cost: expected final cost against the quoted cost, while the order is open.
Quality: usual rejection, moved up or down by machine, shift and heat. Small samples pull towards the usual rate.
Stock: issues of the last 12 months, open orders and spares for installed pumps.
"""
import math
from datetime import timedelta
from statistics import median

from odoo import api, fields, models

from .common import STAGE_NAMES, inr, lakh, many, param
from .project_link import BEFORE_PRODUCTION

USUAL_DAYS = {'order': 3, 'design': 7, 'material': 20, 'production': 6, 'testing': 2, 'released': 2}
LIVE = ('order', 'design', 'material', 'production', 'testing', 'released')
SHIFT_MINUTES = 480
PRIOR = 25          # pieces of usual behaviour mixed into every rate
CUT_CODES = ('VMC-1', 'CNC-1')


class MpStageLog(models.Model):
    _name = 'mp.stage.log'
    _description = 'Days spent in each stage'
    _order = 'id'

    job_id = fields.Many2one('mp.job', required=True, ondelete='cascade', index=True)
    stage = fields.Char(required=True, index=True)
    date_in = fields.Date(required=True)
    date_out = fields.Date()


class MpJob(models.Model):
    _inherit = 'mp.job'

    stage_log_ids = fields.One2many('mp.stage.log', 'job_id')
    forecast_date = fields.Date('Expected dispatch', compute='_compute_forecast')
    slip_days = fields.Integer('Days it will slip', compute='_compute_forecast')
    forecast_reason = fields.Char('Why', compute='_compute_forecast')
    margin_alerted = fields.Boolean(copy=False)

    # ------------------------------------------------------------------ stage history
    @api.model_create_multi
    def create(self, vals_list):
        jobs = super().create(vals_list)
        jobs._start_log()
        return jobs

    def _start_log(self):
        self.env['mp.stage.log'].sudo().create([
            {'job_id': j.id, 'stage': j.stage, 'date_in': j.stage_date or fields.Date.context_today(j)}
            for j in self if not j.sudo().stage_log_ids])

    def write(self, vals):
        res = super().write(vals)
        if 'stage' in vals or 'stage_date' in vals:
            Log = self.env['mp.stage.log'].sudo()
            for j in self:
                logs = j.sudo().stage_log_ids.sorted('id')
                last = logs[-1:]
                day = j.stage_date or fields.Date.context_today(j)
                if last.stage != j.stage:
                    last.date_out = day
                    Log.create({'job_id': j.id, 'stage': j.stage, 'date_in': day})
                elif last.date_in != day:
                    last.date_in = day
                    logs[-2:-1].date_out = day
        return res

    # ------------------------------------------------------------------ delivery
    def _compute_forecast(self):
        P = self.env['mp.predict']
        live = self.filtered(lambda j: j.stage in LIVE)
        data = P._delivery(live) if live else {}
        for j in self:
            f = data.get(j.id)
            j.forecast_date = f['date'] if f else False
            j.slip_days = f['slip'] if f else 0
            j.forecast_reason = f['why'] if f else False

    @api.model
    def _cron_margin_alert(self):
        """Daily: warn the Production Head once when an open order starts losing margin."""
        limit = param(self.env, 'erosion_points')
        head = self.env.ref('ochre_malharpumps.group_prod_head').sudo().user_ids[:1]
        for j in self.sudo().search([('stage', 'in', LIVE), ('margin_alerted', '=', False)]):
            if j.erosion_points >= limit:
                j.margin_alerted = True
                text = 'Margin %.1f%% against %.1f%% quoted: %s' % (j.expected_margin_pct, j.quoted_margin_pct, j.erosion_reason or '')
                j.message_post(body=text)
                j.activity_schedule('mail.mail_activity_data_todo', summary=text[:200], user_id=(head or j.user_id).id)
        return True


class MpPredict(models.AbstractModel):
    _name = 'mp.predict'
    _description = 'Factory forecasts'

    # ------------------------------------------------------------------ shared facts
    @api.model
    def _today(self):
        return fields.Date.context_today(self)

    @api.model
    def _usual_days(self):
        out = {}
        for st, default in USUAL_DAYS.items():
            logs = self.env['mp.stage.log'].sudo().search([('stage', '=', st), ('date_out', '!=', False)], order='id desc', limit=40)
            days = [(l.date_out - l.date_in).days for l in logs]
            out[st] = max(int(round(median(days))), 1) if len(days) >= 4 else default
        return out

    @api.model
    def _vendor_delay(self):
        """Average days late per vendor over received orders."""
        late = {}
        for po in self.env['purchase.order'].sudo().search([('state', '=', 'purchase'), ('effective_date', '!=', False)]):
            planned = [l.date_planned for l in po.order_line if l.date_planned]
            if planned:
                late.setdefault(po.partner_id.id, []).append(max((po.effective_date.date() - min(planned).date()).days, 0))
        extra = param(self.env, 'late_vendor_days')
        return {v: sum(d) / len(d) + extra for v, d in late.items()}, extra

    @api.model
    def _arrival(self, mat, delays, today):
        """(date, part name, reason) for a material still awaited. None when it is already in the stores."""
        if mat.source == 'stock' or mat.received_qty >= mat.qty - 1e-6:
            return None
        per_vendor, extra = delays
        usual = int(round(per_vendor.get(mat.vendor_id.id, extra)))
        name = mat.product_id.display_name
        if mat.status in ('to_order', 'rfq'):
            seller = mat.product_id.sudo().seller_ids[:1]
            lead = int(seller.delay or 14)
            text = 'not ordered, %d days to arrive' % (lead + usual)
            quick = min(((int(s.delay + per_vendor.get(s.partner_id.id, extra)), s.partner_id.name) for s in mat.product_id.sudo().seller_ids[1:]), default=None)
            if quick and quick[0] < lead + usual:
                text += ', %s takes %d' % (quick[1], quick[0])
            return today + timedelta(days=lead + usual), name, text
        vendor = mat.purchase_id.sudo().partner_id
        usual = int(round(per_vendor.get(vendor.id, extra)))
        due = mat.expected_date or today
        eta = due + timedelta(days=usual)
        if eta <= today:
            eta = today + timedelta(days=3)
        if mat.late_days:
            return eta, name, '%s late, %s is usually %d days late' % (many(mat.late_days, 'day'), vendor.name, usual)
        return eta, name, 'from %s, expected %s' % (vendor.name, eta.strftime('%d %b'))

    @api.model
    def _delivery(self, jobs):
        today = self._today()
        usual, delays = self._usual_days(), self._vendor_delay()
        out = {}
        for job in jobs:
            rec = job.sudo()
            why = []
            st = rec.stage
            left = max(usual[st] - rec.days_in_stage, 1) if st != 'material' else 1
            if st == 'order' and rec.advance_short > 1:
                left = max(left, 5)
                why.append('advance of %s not received' % inr(rec.advance_short))
            elif st == 'design':
                waiting = rec.document_ids.filtered(lambda d: d.state != 'approved')
                stuck = waiting.filtered(lambda d: d.state == 'submitted')
                if stuck:
                    left = max(left, 3)
                    why.append('%s with customer %d days' % (stuck[0].name, max(stuck.mapped('days_with_customer'))))
                elif waiting:
                    why.append('%d drawings open' % len(waiting))
            elif st == 'released' and rec.dispatch_short > 1:
                left = max(left, 4)
                why.append('%s due before dispatch' % inr(rec.dispatch_short))
            elif st == 'testing':
                fails = rec.unit_ids.filtered(lambda u: u.test_result == 'fail')
                if fails:
                    left = max(left, 4)
                    why.append('%s failed the test' % ', '.join(fails.mapped('serial')))
                if rec.tpi_required and not rec.tpi_witnessed:
                    left = max(left, 5)
                    why.append('inspection by %s pending' % (rec.tpi_agency or 'third party'))
            etas = [a for a in (self._arrival(m, delays, today) for m in rec.material_ids) if a] if st in BEFORE_PRODUCTION else []
            if etas:
                longest = max(etas, key=lambda a: a[0])
            if st == 'material':
                if etas:
                    etas.sort(key=lambda a: a[0], reverse=True)
                    left = max(left, (etas[0][0] - today).days)
                    why += ['%s %s' % (e[1], e[2]) for e in etas[:2]]
            for w in rec.jobwork_ids.filtered(lambda w: w.state == 'out' and w.overdue_days):
                left += 2
                why.append('%s is %s overdue at %s' % (w.name, many(w.overdue_days, 'day'), w.partner_id.name))
            minutes = sum(max(w.duration_expected - w.duration, 0) for w in rec.production_ids.workorder_ids if w.state not in ('done', 'cancel'))
            shop = math.ceil(minutes / SHIFT_MINUTES)
            if st == 'production':
                left = max(left, shop)
                why.append('%d machine hours left' % round(minutes / 60.0))
            days = left
            for later in LIVE[LIVE.index(st) + 1:]:
                if later == 'production':
                    days += max(usual[later], shop)
                elif later == 'material' and etas:           # parts are ordered once the drawings are cleared
                    wait = max((longest[0] - today).days, 1)
                    days += wait
                    why.append('longest part is %s, %d days' % (longest[1], wait))
                else:
                    days += usual[later]
            date = today + timedelta(days=days)
            slip = max((date - rec.promised_date).days, 0) if rec.promised_date else 0
            if not why:
                why.append('%s and later stages take about %d days' % (STAGE_NAMES[st], days))
            text = '; '.join(why[:3])
            out[job.id] = {'date': date, 'slip': slip, 'why': text[:1].upper() + text[1:]}
        return out

    # ------------------------------------------------------------------ material
    @api.model
    def _shortages(self):
        """Parts that will not be in the stores when the machine needs them."""
        today = self._today()
        delays = self._vendor_delay()
        usual = self._usual_days()
        out = []
        jobs = self.env['mp.job'].search([('stage', 'in', BEFORE_PRODUCTION + ('production',))])
        draw = {}
        for job in jobs.sorted(lambda j: j.promised_date or today):
            rec = job.sudo()
            after = usual['testing'] + usual['released'] + usual['production']
            start = today if rec.stage == 'production' else max((rec.promised_date or today) - timedelta(days=after), today)
            for m in rec.material_ids:
                if m.source == 'stock':
                    if rec.stage == 'production':
                        continue
                    p = m.product_id
                    have = draw.setdefault(p.id, p.sudo().qty_available)
                    draw[p.id] = have - m.qty
                    if have < m.qty:
                        short = m.qty - max(have, 0)
                        out.append({'job': job, 'mat': m, 'need': start, 'eta': False, 'gap': 0, 'why': '%g short in stock' % short, 'level': 'red'})
                    continue
                arr = self._arrival(m, delays, today)
                if arr and arr[0] > start:
                    gap = (arr[0] - start).days
                    out.append({'job': job, 'mat': m, 'need': start, 'eta': arr[0], 'gap': gap, 'why': arr[2], 'level': 'red' if gap > 3 else 'amber'})
        return sorted(out, key=lambda r: -r['gap'])

    # ------------------------------------------------------------------ quality
    @api.model
    def _reject_rates(self):
        rows = self.env['mp.inspection'].sudo().search([])
        total, bad = sum(rows.mapped('checked')), sum(rows.mapped('rejected'))
        base = bad / total if total else 0.02

        def rate(sel):
            c, r = sum(sel.mapped('checked')), sum(sel.mapped('rejected'))
            return (r + PRIOR * base) / (c + PRIOR), c

        machine = {w.id: rate(rows.filtered(lambda i: i.workcenter_id == w)) for w in rows.workcenter_id}
        shift = {s: rate(rows.filtered(lambda i: i.shift == s)) for s in ('day', 'night')}
        heat = {h.id: rate(rows.filtered(lambda i: i.heat_id == h)) for h in rows.heat_id}
        vendor = {v.id: rate(rows.filtered(lambda i: i.vendor_id == v)) for v in rows.vendor_id}
        return {'base': max(base, 0.001), 'n': total, 'machine': machine, 'shift': shift, 'heat': heat, 'vendor': vendor}

    @api.model
    def _heat_of(self, wo):
        parts = wo.sudo().production_id.move_raw_ids.product_id
        return wo.sudo().mp_job_id.heat_ids.filtered(lambda h: h.product_id in parts).sorted(lambda h: -h.reject_pct)[:1]

    @api.model
    def _scrap(self, wo, R=None):
        """Expected rejection for one job card: {'pct', 'why', 'better'}."""
        R = R or self._reject_rates()
        base = R['base']
        heat = self._heat_of(wo)
        f = []
        m = R['machine'].get(wo.workcenter_id.id)
        if m:
            f.append((m[0] / base, wo.workcenter_id.name))
        shift = wo.mp_shift or 'day'
        f.append((R['shift'][shift][0] / base, '%s shift' % shift))
        if heat:
            h = R['heat'].get(heat.id) or R['vendor'].get(heat.vendor_id.id)
            if h:
                f.append((h[0] / base, 'heat %s from %s' % (heat.name, heat.vendor_id.name)))
        pct = min(base * math.prod(x[0] for x in f), 0.6) * 100
        high = [x for x in sorted(f, reverse=True) if x[0] > 1.15]
        why = ', '.join('%s %.1f times usual' % (n, x) for x, n in high) or 'near the usual rate'
        better = ''
        if shift == 'night':
            alt = pct * R['shift']['day'][0] / R['shift']['night'][0]
            if pct - alt > 1:
                better = 'Day shift: %.0f%%' % alt
        return {'pct': pct, 'why': why[:1].upper() + why[1:], 'better': better}

    @api.model
    def _scrap_list(self):
        R = self._reject_rates()
        wos = self.env['mrp.workorder'].search([('state', 'not in', ('done', 'cancel')), ('mp_job_id.stage', 'in', BEFORE_PRODUCTION + ('production',)),
                                               ('workcenter_id.code', 'in', CUT_CODES)])
        rows = [dict(self._scrap(w, R), wo=w) for w in wos]
        return sorted(rows, key=lambda r: -r['pct']), R

    # ------------------------------------------------------------------ stock
    @api.model
    def _stock(self):
        """Hold level and dead stock for every bought component."""
        today = self._today()
        products = self.env['product.product'].search([('is_storable', '=', True), ('bom_ids', '=', False)]).filtered(lambda p: p.purchase_ok)
        if not products:
            return []
        Move = self.env['stock.move'].sudo()
        year = fields.Datetime.now() - timedelta(days=365)
        used, last = {}, {}
        for mv in Move.search([('state', '=', 'done'), ('product_id', 'in', products.ids), ('location_id.usage', '=', 'internal'),
                               ('location_dest_id.usage', '!=', 'internal')]):
            pid = mv.product_id.id
            last[pid] = max(last.get(pid, mv.date), mv.date)
            if mv.date >= year:
                used[pid] = used.get(pid, 0) + mv.quantity
        orders, tied, tied_coming = {}, {}, {}
        for m in self.env['mp.job.material'].sudo().search([('job_id.stage', 'in', BEFORE_PRODUCTION + ('production',))]):
            pid = m.product_id.id
            orders[pid] = orders.get(pid, 0) + m.qty
            if m.source == 'stock':
                done = m.job_id.production_ids and all(p.state == 'done' for p in m.job_id.production_ids)
                tied[pid] = tied.get(pid, 0) + (0 if done else m.qty)
            else:                                        # bought against the order, so not free for others
                tied[pid] = tied.get(pid, 0) + m.received_qty
                tied_coming[pid] = tied_coming.get(pid, 0) + max(m.ordered_qty - m.received_qty, 0)
        # spares: every installed pump wears its parts at the usual rate
        spares = {}
        Bom = self.env['mrp.bom'].sudo()
        assets = self.env['mp.asset'].sudo().search([])
        for model in assets.model_id:
            n = len(assets.filtered(lambda a: a.model_id == model))
            for bl in Bom._bom_find(model.product_id)[model.product_id].bom_line_ids:
                life = bl.product_id.mp_life_months
                if life:
                    spares[bl.product_id.id] = spares.get(bl.product_id.id, 0) + n * bl.product_qty * 3.0 / life
        in_date = {}
        for q in self.env['stock.quant'].sudo().search([('product_id', 'in', products.ids), ('location_id.usage', '=', 'internal'), ('quantity', '>', 0)]):
            in_date[q.product_id.id] = min(in_date.get(q.product_id.id, q.in_date), q.in_date)
        dead_after = param(self.env, 'dead_days', lambda v: int(float(v)))
        out = []
        for p in products:
            rec = p.sudo()
            on, coming = rec.qty_available, rec.incoming_qty
            u, o, sp = used.get(p.id, 0), orders.get(p.id, 0), spares.get(p.id, 0)
            seller = rec.seller_ids[:1]
            lead = int(seller.delay or 14)
            # parts bought order by order are held only when installed pumps also need them as spares
            held = rec.mp_from_stock or rec.mp_life_months
            daily = u / 365.0 + sp / 90.0 if held else 0.0
            hold = math.ceil(daily * lead * 1.5) if daily else 0
            need90 = o + sp
            seen = last.get(p.id) or in_date.get(p.id)
            idle = (today - seen.date()).days if seen else 0
            free = on + coming - tied.get(p.id, 0) - tied_coming.get(p.id, 0)
            row = {'product': p, 'on': on, 'coming': coming, 'used': u, 'orders': o, 'spares': sp, 'hold': hold, 'need': need90, 'idle': idle,
                   'value': on * rec.standard_price, 'locked': 0.0, 'buy': 0, 'state': 'ok', 'why': ''}
            if on > 0 and idle >= dead_after and not o:
                row.update(state='dead', locked=row['value'], why='No issue for %d days' % idle)
            elif on > 0 and daily and free > hold and free / (daily * 30) > 12:
                extra = free - max(daily * 365, hold)
                row.update(state='slow', locked=max(extra, 0) * rec.standard_price, why='%d months of stock' % round(free / (daily * 30)))
            elif free < hold:
                buy = math.ceil(hold - free)
                row.update(state='buy', buy=buy, why='Holds %d, free %g, %d days to arrive' % (hold, max(free, 0), lead))
            if on or coming or u or o or sp >= 0.5:
                out.append(row)
        rank = {'dead': 0, 'buy': 1, 'slow': 2, 'ok': 3}
        return sorted(out, key=lambda r: (rank[r['state']], -r['locked'], -r['buy']))

    # ------------------------------------------------------------------ screen
    @api.model
    def _money(self):
        u = self.env.user
        return self.env.su or any(u.has_group('ochre_malharpumps.group_%s' % g) for g in
                                  ('director', 'acc_exec', 'sales_head', 'prod_head', 'purchase_head', 'support'))

    @api.model
    def _sec(self, key, title, line, cols, rows, basis='', empty='Nothing to show.'):
        return {'key': key, 'title': title, 'line': line, 'cols': cols, 'rows': rows, 'basis': basis, 'empty': empty}

    @staticmethod
    def _row(cells, rec=None, tone=''):
        return {'cells': cells, 'model': rec._name if rec else False, 'id': rec.id if rec else False, 'tone': tone}

    @api.model
    def _d(self, date):
        return date.strftime('%d\u00a0%b\u00a0%Y') if date else ''

    @api.model
    def sec_delivery(self, jobs=None, only_late=False):
        jobs = jobs if jobs is not None else self.env['mp.job'].search([('stage', 'in', LIVE)])
        data = self._delivery(jobs)
        items = sorted(jobs, key=lambda j: -data[j.id]['slip'])
        late = [j for j in items if data[j.id]['slip'] > 0]
        rows = [self._row([j.name, j.partner_id.name, STAGE_NAMES[j.stage], self._d(j.promised_date), self._d(data[j.id]['date']),
                           many(data[j.id]['slip'], 'day') if data[j.id]['slip'] else 'On time', data[j.id]['why']], j,
                          'red' if data[j.id]['slip'] > 7 else ('amber' if data[j.id]['slip'] else '')) for j in (late if only_late else items)]
        value = ' worth %s' % lakh(sum(j.value for j in late)) if late and self._money() else ''
        line = '%d of %d open orders will miss the promised date%s.' % (len(late), len(items), value) if items else 'No open orders.'
        return self._sec('delivery', 'Which orders will be late', '' if only_late else line, ['Works order', 'Customer', 'Stage', 'Promised', 'Expected', 'Slip', 'Why'], rows,
                         'Usual days per stage from past orders, each vendor\u2019s usual delay, and machine hours left.')

    @api.model
    def sec_material(self):
        items = self._shortages()
        n = len({r['job'].id for r in items})
        rows = [self._row([r['mat'].product_id.display_name, '%g' % r['mat'].qty, '%s, %s' % (r['job'].name, r['job'].partner_id.name), self._d(r['need']),
                           self._d(r['eta']) or 'Not planned', many(r['gap'], 'day') if r['gap'] else '', r['why']], r['job'], r['level']) for r in items]
        line = '%d parts will reach the stores after the machine needs them. %d orders will wait.' % (len(items), n) if items else 'Every part arrives before it is needed.'
        return self._sec('material', 'Shortages before they stop the line', line, ['Part', 'Quantity', 'For', 'Needed by', 'Expected', 'Gap', 'Why'], rows,
                         'Need date is the promised date less the usual production, testing and QC days.')

    @api.model
    def sec_cost(self, jobs=None):
        if not self._money():
            return None
        limit = param(self.env, 'erosion_points')
        jobs = jobs if jobs is not None else self.env['mp.job'].search([('stage', 'in', LIVE)])
        items = sorted(jobs, key=lambda j: -j.erosion_points)
        bad = [j for j in items if j.erosion_points >= limit]
        rows = [self._row([j.name, j.partner_id.name, STAGE_NAMES[j.stage], inr(j.quoted_per_pump), inr(j.expected_per_pump), '%.1f%%' % j.quoted_margin_pct,
                           '%.1f%%' % j.expected_margin_pct, '%.1f' % max(j.erosion_points, 0), j.erosion_reason or 'As quoted'], j,
                          'red' if j.erosion_points >= 2 * limit else ('amber' if j.erosion_points >= limit else '')) for j in items]
        lost = sum(j.expected_cost - j.planned_cost for j in bad)
        line = '%d open orders are losing margin, %s so far.' % (len(bad), lakh(lost)) if bad else 'No open order is losing margin beyond %.1f points.' % limit
        return self._sec('cost', 'Margin lost while the job is running', line,
                         ['Works order', 'Customer', 'Stage', 'Quoted per pump', 'Expected per pump', 'Quoted margin', 'Expected margin', 'Points lost', 'Where it went'],
                         rows, 'Material, machining, job work and testing. Warns at %.1f points.' % limit)

    @api.model
    def sec_quality(self):
        items, R = self._scrap_list()
        rows = [self._row(['%s, %s' % (r['wo'].production_id.name, r['wo'].name), r['wo'].mp_partner_id.name or '', r['wo'].workcenter_id.name,
                           dict(r['wo']._fields['mp_shift'].selection).get(r['wo'].mp_shift, ''), '%.0f%%' % r['pct'], r['why'], r['better']], r['wo'],
                          'red' if r['pct'] >= 15 else ('amber' if r['pct'] >= 8 else '')) for r in items]
        high = sum(1 for r in items if r['pct'] >= 8)
        line = '%d job cards carry a high scrap risk. Usual rejection is %.1f%% over %d pieces checked.' % (high, R['base'] * 100, R['n'])
        return self._sec('quality', 'Scrap risk by machine, shift and heat', line, ['Job card', 'Customer', 'Machine', 'Shift', 'Risk', 'Why', 'Better'], rows,
                         'Past rejection by machine, shift and heat. Few pieces checked means the figure stays near the usual rate.')

    @api.model
    def sec_stock(self, only=None):
        items = [r for r in self._stock() if (r['state'] in only if only else r['state'] != 'ok')]
        money = self._money()
        label = {'dead': 'Dead stock', 'slow': 'Slow', 'buy': 'Buy', 'ok': 'Enough'}
        rows = [self._row([r['product'].display_name, '%g' % r['on'], '%g' % r['coming'], '%g' % r['used'], '%g' % r['orders'], '%.1f' % r['spares'], '%d' % r['hold'],
                           'Buy %d' % r['buy'] if r['state'] == 'buy' else label[r['state']], inr(r['locked']) if r['locked'] and money else '', r['why']],
                          r['product'], {'dead': 'red', 'slow': 'amber', 'buy': 'blue'}.get(r['state'], '')) for r in items]
        locked = sum(r['locked'] for r in items)
        n_buy = sum(1 for r in items if r['state'] == 'buy')
        n_dead = sum(1 for r in items if r['state'] == 'dead')
        line = '%d items to buy, %d dead items.' % (n_buy, n_dead) + (' %s is locked in dead and slow stock.' % inr(locked) if money and locked else '')
        return self._sec('stock', 'What to hold, and what is stuck', line,
                         ['Item', 'In stock', 'Coming', 'Used in 12 months', 'For open orders', 'Spares, 3 months', 'Hold', 'Do this', 'Rupees locked', 'Why'], rows,
                         'Issues of the last 12 months, open orders, and usual life of parts in installed pumps.')

    @api.model
    def sec_jobwork(self):
        W = self.env['mp.jobwork'].search([('state', '=', 'out')])
        late = W.filtered(lambda w: w.overdue_days > 0)
        rows = [self._row([w.name, w.partner_id.name, w.product_id.display_name, w.heat_id.name or '', '%d of %d' % (w.qty_out, w.qty_sent), self._d(w.date_due),
                           many(w.overdue_days, 'day') if w.overdue_days else 'Not due', w.job_id.name or ''], w, 'red' if w.overdue_days > 5 else ('amber' if w.overdue_days else ''))
                for w in W.sorted(lambda w: -w.overdue_days)]
        line = '%d castings are outside on %d challans. %d challans are overdue.' % (sum(W.mapped('qty_out')), len(W), len(late))
        return self._sec('jobwork', 'Castings sent out for machining', line, ['Challan', 'Job worker', 'Casting', 'Heat', 'Still outside', 'Due back', 'Overdue', 'Works order'], rows)

    @api.model
    def sec_vendor(self):
        rows, groups = [], {}
        for i in self.env['mp.inspection'].search([('vendor_id', '!=', False)]):
            g = groups.setdefault((i.vendor_id, i.heat_id), [0, 0, 0, i])
            g[0] += i.checked
            g[1] += i.rejected
            g[2] += i.rejected if i.fault == 'foundry' else 0
        for (v, h), (c, r, fnd, _i) in sorted(groups.items(), key=lambda kv: -(kv[1][1] / kv[1][0])):
            pct = r / c * 100
            rows.append(self._row([v.name, h.name, h.product_id.display_name, str(c), str(r), '%.0f%%' % pct, str(fnd)], h, 'red' if pct >= 15 else ('amber' if pct >= 8 else '')))
        line = 'Worst heat: %s from %s, %s rejected.' % (rows[0]['cells'][1], rows[0]['cells'][0], rows[0]['cells'][5]) if rows else 'No inspection recorded yet.'
        return self._sec('vendor', 'Rejection by foundry and heat number', line, ['Foundry', 'Heat', 'Casting', 'Checked', 'Rejected', 'Rate', 'Foundry fault'], rows)

    @api.model
    def sec_monitor(self):
        if not self.env['mp.monitor'].has_access('read'):
            return None
        M = self.env['mp.monitor'].search([])
        rows = [self._row([m.asset_id.name, m.partner_id.name, dict(m._fields['state'].selection)[m.state], m.note or '', m.ticket_id.sudo().name or '', m.amc_id.sudo().name or 'No AMC'],
                          m, {'zalarm': 'red', 'warn': 'amber'}.get(m.state, '')) for m in M]
        al, wa = len(M.filtered(lambda m: m.state == 'zalarm')), len(M.filtered(lambda m: m.state == 'warn'))
        line = '%d pumps watched: %d in alarm, %d rising.' % (len(M), al, wa)
        if any(M.mapped('simulated')):
            line += ' Readings are simulated for this demo.'
        return self._sec('monitor', 'Pumps at customer sites', line, ['Pump', 'Customer', 'State', 'What it says', 'Ticket', 'AMC'], rows)

    @api.model
    def get_screen(self):
        secs = [self.sec_delivery(), self.sec_material(), self.sec_cost(), self.sec_quality(), self.sec_stock()]
        return {'sections': [s for s in secs if s], 'today': self._d(self._today())}
