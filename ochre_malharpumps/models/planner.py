"""Shop planner: job cards by machine or by operator, and maintenance, on one drag and drop board."""
from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import need

DAY_START = time(9, 0)
DAY_MINUTES = 480


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

    mp_workcenter_id = fields.Many2one('mrp.workcenter', string='Machine', help='Job cards on this machine clash with its maintenance.')


class MpPlanner(models.AbstractModel):
    _name = 'mp.planner'
    _description = 'Shop planner'

    def _tz(self):
        return pytz.timezone(self.env.user.tz or 'Asia/Kolkata')

    def _utc(self, day, minutes=0):
        local = self._tz().localize(datetime.combine(day, DAY_START)) + timedelta(minutes=minutes)
        return local.astimezone(pytz.utc).replace(tzinfo=None)

    def _local(self, dt):
        return pytz.utc.localize(dt).astimezone(self._tz()) if dt else None

    @api.model
    def _days(self, start, count):
        days, day = [], start
        while len(days) < count:
            if day.weekday() != 6:
                days.append(day)
            day += timedelta(days=1)
        return days

    @api.model
    def _open_cards(self):
        return self.env['mrp.workorder'].search([('state', 'not in', ('done', 'cancel')), ('production_id.state', 'not in', ('done', 'cancel', 'draft'))])

    @api.model
    def get_board(self, mode='machine', start=None, count=8):
        """mode: machine, operator or maintenance."""
        today = fields.Date.context_today(self)
        start = fields.Date.to_date(start) if start else today
        days = self._days(start, count)
        keys = [fields.Date.to_string(d) for d in days]
        rows, cards = [], []
        down = {}
        for req in self.env['maintenance.request'].sudo().search([('schedule_date', '!=', False), ('state', 'not in', ('done', 'cancelled')),
                                                                   ('equipment_id.mp_workcenter_id', '!=', False)]):
            down.setdefault(req.equipment_id.mp_workcenter_id.id, set()).add(fields.Date.to_string(self._local(req.schedule_date).date()))
        if mode == 'maintenance':
            for eq in self.env['maintenance.equipment'].sudo().search([]):
                rows.append({'id': eq.id, 'name': eq.name, 'sub': eq.mp_workcenter_id.name or eq.category_id.name or ''})
            for req in self.env['maintenance.request'].sudo().search([('state', 'not in', ('done', 'cancelled'))]):
                at = self._local(req.schedule_date)
                cards.append({'id': req.id, 'model': 'maintenance.request', 'row': req.equipment_id.id, 'day': fields.Date.to_string(at.date()) if at else '',
                              'title': req.name, 'sub': dict(req._fields['maintenance_type'].selection).get(req.maintenance_type, ''), 'minutes': int((req.duration or 1) * 60),
                              'tone': 'red' if req.priority == '3' else '', 'flags': [], 'at': at.strftime('%H:%M') if at else ''})
        else:
            wos = self._open_cards()
            P = self.env['mp.predict']
            R = P._reject_rates()
            if mode == 'machine':
                rows = [{'id': w.id, 'name': w.name, 'sub': 'Maintenance on %s' % ', '.join(fields.Date.to_date(k).strftime('%d %b') for k in sorted(down.get(w.id, ())) if k in keys) if down.get(w.id) and set(down[w.id]) & set(keys) else ''}
                        for w in self.env['mrp.workcenter'].search([])]
            else:
                people = wos.mp_operator_id | self.env['hr.employee'].sudo().search([('user_id', '=', False), ('department_id.name', '=', 'Production')])
                rows = [{'id': p.id, 'name': p.name, 'sub': p.sudo().job_title or ''} for p in people.sudo()]
                rows.append({'id': 0, 'name': 'Not assigned', 'sub': ''})
            for w in wos.sorted(lambda w: (w.date_start or datetime.max, w.production_id.id, w.sequence)):
                at = self._local(w.date_start) if w.date_start else None
                left = int(max(w.duration_expected - w.duration, 5))
                flags, tone = [], ''
                if at:
                    before = [b for b in w.blocked_by_workorder_ids if b.state not in ('done', 'cancel')]
                    if any(b.date_start and b.date_start > w.date_start for b in before):
                        flags.append('Before the earlier operation')
                    if fields.Date.to_string(at.date()) in down.get(w.workcenter_id.id, ()):
                        flags.append('Machine under maintenance')
                if w.workcenter_id.code in ('VMC-1', 'CNC-1'):
                    s = P._scrap(w, R)
                    if s['pct'] >= 8:
                        flags.append('Scrap risk %.0f%%' % s['pct'])
                if any(f.startswith(('Before', 'Machine')) for f in flags):
                    tone = 'red'
                elif flags:
                    tone = 'amber'
                elif w.state == 'progress':
                    tone = 'green'
                cards.append({'id': w.id, 'model': 'mrp.workorder', 'row': w.workcenter_id.id if mode == 'machine' else (w.mp_operator_id.id or 0),
                              'day': (max(fields.Date.to_string(at.date()), keys[0]) if start == today else fields.Date.to_string(at.date())) if at else '',
                              'title': w.mp_partner_id.name or w.production_id.name, 'sub': '%s, %g nos' % (w.name, w.qty_production),
                              'other': (w.mp_operator_id.name or '') if mode == 'machine' else w.workcenter_id.name,
                              'minutes': left, 'tone': tone, 'flags': flags, 'at': at.strftime('%H:%M') if at else '', 'night': w.mp_shift == 'night',
                              'ready': '%g ready' % w.qty_ready if w.state == 'ready' and w.blocked_by_workorder_ids and w.qty_ready else ''})
        load = {}
        for c in cards:
            if c['day'] in keys:
                i, mins = keys.index(c['day']), c['minutes']
                while mins > 0 and i < len(keys):
                    k = '%s|%s' % (c['row'], keys[i])
                    take = min(mins, DAY_MINUTES)
                    load[k] = load.get(k, 0) + take
                    mins -= take
                    i += 1
        return {'mode': mode, 'rows': rows, 'days': [{'key': k, 'label': d.strftime('%a %d %b'), 'today': d == today} for k, d in zip(keys, days)],
                'cards': cards, 'load': {k: round(v / DAY_MINUTES * 100) for k, v in load.items()},
                'can_edit': self.env.user.has_group('ochre_malharpumps.group_prod_exec') or self.env.user.has_group('ochre_malharpumps.group_director')}

    @api.model
    def _place(self, wo, day):
        """Put a job card after what is already planned on that machine that day."""
        day_from, day_to = self._utc(day), self._utc(day, DAY_MINUTES * 2)
        same = self.env['mrp.workorder'].sudo().search([('workcenter_id', '=', wo.workcenter_id.id), ('id', '!=', wo.id), ('state', 'not in', ('done', 'cancel')),
                                                        ('date_start', '>=', day_from), ('date_start', '<', day_to)])
        start = max([day_from] + [w.date_finished for w in same if w.date_finished and w.date_finished < day_to])
        minutes = max(wo.duration_expected - wo.duration, 5)
        wo.with_context(bypass_duration_calculation=True).write({'date_start': start, 'date_finished': start + timedelta(minutes=minutes)})

    @api.model
    def move_card(self, model, card_id, mode, row_id, day):
        need(self.env, 'ochre_malharpumps.group_prod_exec', 'plan the shop')
        if model == 'maintenance.request':
            req = self.env['maintenance.request'].sudo().browse(card_id).exists()
            day = fields.Date.to_date(day)
            length = timedelta(hours=req.duration or 1)
            begin = self._utc(day)
            req.write({'schedule_date': begin, 'schedule_end': begin + length, 'equipment_id': row_id or req.equipment_id.id})
            return True
        if model != 'mrp.workorder':
            raise UserError(self.env._('This card cannot be planned here.'))
        wo = self.env['mrp.workorder'].browse(card_id).exists()
        if wo.state in ('done', 'cancel'):
            raise UserError(self.env._('This job card is finished.'))
        if mode == 'machine' and row_id and row_id != wo.workcenter_id.id:
            if wo.state == 'progress':
                raise UserError(self.env._('This job card is running. Stop it before changing the machine.'))
            wo.with_context(bypass_duration_calculation=True).workcenter_id = row_id
        if mode == 'operator':
            wo.mp_operator_id = row_id or False
        if day:
            self._place(wo, fields.Date.to_date(day))
        return True

    @api.model
    def toggle_shift(self, card_id):
        need(self.env, 'ochre_malharpumps.group_prod_exec', 'change the shift')
        wo = self.env['mrp.workorder'].browse(card_id)
        wo.mp_shift = 'day' if wo.mp_shift == 'night' else 'night'
        return True

    @api.model
    def auto_plan(self):
        """Plan every open job card once: earliest promised order first, each operation after the one before it."""
        need(self.env, 'ochre_malharpumps.group_prod_exec', 'plan the shop')
        today = fields.Date.context_today(self)
        days = self._days(today, 60)
        free = {}                                    # machine: minutes used from today, on working days
        down = {}
        for req in self.env['maintenance.request'].sudo().search([('schedule_date', '!=', False), ('state', 'not in', ('done', 'cancelled')), ('equipment_id.mp_workcenter_id', '!=', False)]):
            down.setdefault(req.equipment_id.mp_workcenter_id.id, set()).add(self._local(req.schedule_date).date())
        # orders whose advance has not come stay in the waiting list
        cards = self._open_cards().filtered(lambda w: w.mp_job_id and not (w.mp_job_id.stage == 'order' and w.mp_job_id.sudo().advance_short > 1))
        rank = {'production': 0, 'material': 1, 'design': 2, 'order': 3}
        P = self.env['mp.predict']
        usual, delays = P._usual_days(), P._vendor_delay()
        for job in cards.mp_job_id.sorted(lambda j: (rank.get(j.stage, 9), j.promised_date or today)):
            gap = {'production': 0, 'material': 1, 'design': 1, 'order': 1}.get(job.stage, 0)
            wait = 0
            if gap and job.forecast_date:
                wait = max((job.forecast_date - today).days - usual['testing'] - usual['released'] - usual['production'], 1)
            for mo in cards.filtered(lambda w: w.mp_job_id == job).production_id:
                if job.stage == 'material':                  # each pump model waits only for its own parts
                    parts = mo.move_raw_ids.product_id
                    etas = [P._arrival(m, delays, today) for m in job.sudo().material_ids if m.product_id in parts]
                    wait = max([(e[0] - today).days for e in etas if e] or [1])
                first = next((i for i, d in enumerate(days) if d >= today + timedelta(days=wait)), 0)
                ready = min(first, len(days) - 10) * DAY_MINUTES
                for wo in cards.filtered(lambda w: w.production_id == mo).sorted(lambda w: (w.sequence, w.id)):
                    at = int(max(free.get(wo.workcenter_id.id, 0), ready))
                    left = max(wo.duration_expected - wo.duration, 5)
                    while days[min(at // DAY_MINUTES, 59)] in down.get(wo.workcenter_id.id, ()):
                        at = (at // DAY_MINUTES + 1) * DAY_MINUTES
                    if at % DAY_MINUTES and at % DAY_MINUTES + left > DAY_MINUTES:
                        at = (at // DAY_MINUTES + 1) * DAY_MINUTES
                        while days[min(at // DAY_MINUTES, 59)] in down.get(wo.workcenter_id.id, ()):
                            at += DAY_MINUTES
                    at = int(at)
                    start = self._utc(days[min(at // DAY_MINUTES, 59)], at % DAY_MINUTES)
                    end_at = at + left
                    if wo.state == 'progress':
                        free[wo.workcenter_id.id] = end_at
                        ready = end_at
                        continue
                    end = self._utc(days[min(int(end_at) // DAY_MINUTES, 59)], int(end_at) % DAY_MINUTES)
                    wo.with_context(bypass_duration_calculation=True).write({'date_start': start, 'date_finished': max(end, start + timedelta(minutes=5))})
                    free[wo.workcenter_id.id] = end_at
                    ready = end_at
        return len(cards)
