"""Pumps monitored at customer sites. A sensor kit posts readings; the limit check opens the ticket."""
import uuid
from datetime import timedelta

from odoo import api, fields, models

METRICS = [('vibration', 'Vibration', 'mm/s'), ('bearing_temp', 'Bearing temperature', '\u00b0C'), ('current', 'Motor current', 'A')]


class MpMonitor(models.Model):
    _name = 'mp.monitor'
    _description = 'Pump monitoring kit'
    _inherit = ['mail.thread']
    _order = 'state desc, id'

    name = fields.Char('Kit number', required=True)
    asset_id = fields.Many2one('mp.asset', string='Pump', required=True, index=True, ondelete='cascade')
    partner_id = fields.Many2one(related='asset_id.partner_id', store=True, string='Customer')
    model_id = fields.Many2one(related='asset_id.model_id', store=True, string='Model')
    amc_id = fields.Many2one(related='asset_id.amc_id', string='AMC')
    token = fields.Char(default=lambda s: uuid.uuid4().hex, copy=False, readonly=True, groups='ochre_malharpumps.group_service_head,ochre_malharpumps.group_director')
    simulated = fields.Boolean('Simulated readings', help='Readings made for the demonstration, not from a real pump.')
    max_vibration = fields.Float('Vibration limit (mm/s)', default=4.5)
    max_bearing_temp = fields.Float('Bearing temperature limit (\u00b0C)', default=80.0)
    max_current = fields.Float('Motor current limit (A)', default=0.0)
    reading_ids = fields.One2many('mp.reading', 'monitor_id')
    vibration = fields.Float(readonly=True, digits=(6, 1))
    bearing_temp = fields.Float('Bearing temperature', readonly=True, digits=(6, 1))
    current = fields.Float('Motor current', readonly=True, digits=(6, 1))
    last_seen = fields.Datetime(readonly=True)
    state = fields.Selection([('ok', 'Normal'), ('warn', 'Rising'), ('zalarm', 'Alarm')], default='ok', readonly=True, tracking=True)
    note = fields.Char('What it says', readonly=True)
    days_to_limit = fields.Integer('Days to limit', readonly=True)
    ticket_id = fields.Many2one('mp.ticket', string='Open ticket', readonly=True)

    def _add_reading(self, vals, when=None):
        """Store one reading and judge the trend. Opens one ticket per alarm, not one per reading."""
        self.ensure_one()
        self.env['mp.reading'].create(dict(vals, monitor_id=self.id, date=when or fields.Datetime.now()))
        self._judge()

    def _judge(self):
        for m in self:
            rows = m.env['mp.reading'].search([('monitor_id', '=', m.id)], order='date desc', limit=60)
            if not rows:
                continue
            last = rows[0]
            state, notes, soonest = 'ok', [], 0
            since = last.date - timedelta(days=14)
            trend = rows.filtered(lambda r: r.date >= since)
            for key, label, unit in METRICS:
                limit = m['max_%s' % key]
                if not limit:
                    continue
                val = last[key]
                if val > limit:
                    state = 'zalarm'
                    notes.insert(0, '%s %.1f %s, limit %.1f' % (label, val, unit, limit))
                    continue
                slope = m._slope([((r.date - since).total_seconds() / 86400.0, r[key]) for r in trend])
                if slope > 0 and val > limit * 0.6:
                    days = (limit - val) / slope
                    if days <= 30:
                        state = state if state == 'zalarm' else 'warn'
                        soonest = min(soonest or 999, max(int(days), 1))
                        notes.append('%s %.1f %s, reaches %.1f in about %d days' % (label, val, unit, limit, max(int(days), 1)))
            vals = {'vibration': last.vibration, 'bearing_temp': last.bearing_temp, 'current': last.current, 'last_seen': last.date,
                    'state': state, 'note': '; '.join(notes) or 'Within limits', 'days_to_limit': 0 if state == 'zalarm' else soonest}
            if m.ticket_id.state in ('resolved', 'closed'):
                vals['ticket_id'] = False
            m.write(vals)
            if state == 'zalarm' and not m.ticket_id:
                m._open_ticket()

    @staticmethod
    def _slope(points):
        n = len(points)
        if n < 5:
            return 0.0
        mx, my = sum(p[0] for p in points) / n, sum(p[1] for p in points) / n
        den = sum((p[0] - mx) ** 2 for p in points)
        return sum((p[0] - mx) * (p[1] - my) for p in points) / den if den else 0.0

    def _open_ticket(self):
        self.ensure_one()
        ticket = self.env['mp.ticket'].create({
            'asset_id': self.asset_id.id, 'ticket_type': 'breakdown', 'priority': 'high',
            'complaint': 'Raised by monitoring kit %s: %s.' % (self.name, self.note)})
        self.ticket_id = ticket
        head = self.env.ref('ochre_malharpumps.group_service_head').sudo().user_ids[:1]
        if head:
            ticket.activity_schedule('mail.mail_activity_data_todo', summary='Call %s about %s' % (self.partner_id.name, self.asset_id.name), user_id=head.id)

    def action_readings(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mp.reading', 'view_mode': 'graph,list', 'name': self.asset_id.name,
                'domain': [('monitor_id', '=', self.id)]}

    def action_amc_offer(self):
        return self.asset_id.action_amc_offer()


class MpReading(models.Model):
    _name = 'mp.reading'
    _description = 'Pump reading'
    _order = 'date desc, id desc'

    monitor_id = fields.Many2one('mp.monitor', required=True, ondelete='cascade', index=True)
    date = fields.Datetime(required=True, default=fields.Datetime.now, index=True)
    vibration = fields.Float('Vibration (mm/s)', aggregator='avg', digits=(6, 1))
    bearing_temp = fields.Float('Bearing temperature (\u00b0C)', aggregator='avg', digits=(6, 1))
    current = fields.Float('Motor current (A)', aggregator='avg', digits=(6, 1))
