"""Ask the factory. Questions in English or Hinglish are matched to live records.

There is no language model inside: the question is matched to a topic and to names of customers, orders, items and machines,
and the answer comes from the same forecasts the Predictions screen shows. An outside AI assistant can use the same
answers through the MCP address (see controllers).
"""
import re

from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import STAGE_NAMES, inr, lakh, many, need
from .predict import LIVE

# topic: words that point to it, with weight
TOPICS = {
    'delivery': {'late': 3, 'slip': 4, 'delay': 3, 'delayed': 3, 'dispatch': 2, 'deliver': 3, 'delivery': 3, 'promised': 3, 'time': 1, 'der': 3, 'deri': 3, 'atka': 2, 'kab': 2, 'stuck': 2, 'ruka': 2},
    'material': {'shortage': 5, 'shortages': 5, 'short': 3, 'material': 3, 'materials': 3, 'maal': 3, 'castings': 1, 'parts': 2, 'vendor': 2, 'supplier': 2, 'purchase': 2, 'kam': 2, 'line': 1},
    'cost': {'margin': 5, 'cost': 4, 'profit': 4, 'loss': 3, 'losing': 3, 'erosion': 5, 'quoted': 3, 'munafa': 4, 'nuksan': 4, 'kharcha': 4},
    'quality': {'scrap': 5, 'risk': 2, 'shift': 3},
    'vendor': {'heat': 4, 'foundry': 5, 'rejection': 4, 'rejected': 4, 'reject': 4, 'kharab': 4},
    'jobwork': {'jobwork': 6, 'job work': 6, 'challan': 5, 'outside': 4, 'machining': 2, 'bahar': 4, 'sent': 2},
    'stock': {'dead': 5, 'stock': 4, 'spares': 5, 'spare': 5, 'hold': 3, 'slow': 3, 'locked': 4, 'inventory': 4, 'godown': 4, 'seals': 2, 'bearings': 2, 'motors': 2},
    'cash': {'payment': 5, 'paid': 4, 'money': 4, 'cash': 5, 'outstanding': 5, 'balance': 4, 'advance': 5, 'paisa': 5, 'paise': 5, 'baki': 5, 'baaki': 5, 'overdue': 1},
    'load': {'machine': 3, 'machines': 3, 'busy': 4, 'load': 5, 'capacity': 5, 'free': 2, 'cnc': 4, 'vmc': 4, 'hours': 2},
    'test': {'test': 4, 'tests': 4, 'failed': 4, 'fail': 4, 'testing': 4, 'qc': 4},
    'drawing': {'drawing': 5, 'drawings': 5, 'approval': 4, 'approve': 3},
    'monitor': {'vibration': 5, 'sensor': 5, 'monitoring': 5, 'alarm': 5, 'site': 3, 'temperature': 5, 'installed': 3},
    'service': {'ticket': 5, 'tickets': 5, 'complaint': 5, 'breakdown': 5, 'service': 4, 'amc': 4, 'warranty': 4},
    'sales': {'orders': 1, 'sales': 4, 'sale': 4, 'quotation': 4, 'quotations': 4, 'enquiry': 4, 'enquiries': 4, 'booked': 3, 'month': 1},
}
SUGGEST = ['Which orders will slip this week, and why?', 'Which parts will be short before the machine needs them?', 'Where are we losing margin?',
           'Kitna paisa dead stock me phasa hai?', 'Which castings are outside and overdue?', 'Which foundry gives the most rejection?',
           'Narmada ka order kahan atka hai?', 'Create RFQ for Narmada']
NOISE = {'pvt', 'ltd', 'llp', 'llc', 'the', 'and', 'limited', 'company', 'industrial', 'trading', 'services', 'works', 'foods', 'park', 'auto', 'components', 'steel', 'water', 'precision', 'foundry', 'motors', 'engineering',
         'chemicals', 'pumps', 'pump', 'spice', 'logistics', 'dairy', 'heights', 'life', 'sciences', 'processors', 'developers', 'pigments', 'paints', 'textile', 'pharma', 'association', 'salt', 'electric', 'engines', 'diesel'}


class MpAsk(models.AbstractModel):
    _name = 'mp.ask'
    _description = 'Ask the factory'

    @api.model
    def get_start(self):
        return {'suggest': SUGGEST, 'user': self.env.user.name}

    @api.model
    def _find_jobs(self, text):
        """Works orders named in the question by number, sales order, customer or serial."""
        Job = self.env['mp.job']
        m = re.search(r'\bwo[/\s-]*(?:(\d{4})[/\s-]+)?0*(\d{1,4})\b', text)
        if m:
            tail = '%s/%03d' % (m.group(1), int(m.group(2))) if m.group(1) else '/%03d' % int(m.group(2))
            return Job.search([('name', '=like', '%' + tail)])
        m = re.search(r'\bs0*(\d{2,6})\b', text)
        if m:
            jobs = Job.search([('sale_id.name', '=', 'S%05d' % int(m.group(1)))])
            if jobs:
                return jobs
        words = {w for w in re.findall(r'[a-z]{4,}', text)} - NOISE
        found = Job
        for job in Job.search([]):
            name = {w for w in re.findall(r'[a-z]{4,}', (job.partner_id.name or '').lower())} - NOISE
            if name & words:
                found |= job
        live = found.filtered(lambda j: j.stage in LIVE)
        return live or found[:3]

    @api.model
    def _topic(self, text):
        words = re.findall(r'[a-z]+', text)
        best, score = None, 0
        for topic, table in TOPICS.items():
            s = sum(v for k, v in table.items() if (' ' in k and k in text) or k in words)
            if s > score:
                best, score = topic, s
        return best if score >= 3 else None

    @api.model
    def ask(self, question):
        text = ' '.join((question or '').lower().split())
        if not text:
            raise UserError(self.env._('Type a question first.'))
        jobs = self._find_jobs(text)
        command = self._command(text, jobs)
        if command:
            return command
        topic = self._topic(text)
        P = self.env['mp.predict']
        if jobs and topic in (None, 'delivery', 'material', 'cash', 'drawing', 'test', 'sales', 'cost'):
            return self._about_jobs(jobs, topic)
        week = 'week' in text or 'hafte' in text or 'hafta' in text
        if topic == 'delivery':
            return self._slips(week)
        makers = {'material': P.sec_material, 'cost': P.sec_cost, 'quality': P.sec_quality, 'vendor': P.sec_vendor, 'jobwork': P.sec_jobwork, 'monitor': P.sec_monitor}
        if topic in makers:
            sec = makers[topic]()
            if not sec:
                return self._answer('You do not have access to these figures. Ask your department head.')
            return self._answer(sec['line'], [sec])
        if topic == 'stock':
            only = ['dead', 'slow'] if re.search(r'dead|slow|locked|phasa|phase|fasa', text) else None
            sec = P.sec_stock(only)
            return self._answer(sec['line'], [sec])
        if topic:
            return getattr(self, '_about_%s' % topic)()
        return self._answer('I could not match this to the factory records. I can answer about late orders, material shortages, margin, scrap and rejection, '
                            'job work, stock, payments, machine load, tests, drawings, service and sales. A customer name or works order number also works.', ok=False)

    def _answer(self, text, sections=None, action=None, ok=True):
        return {'text': text, 'sections': [s for s in (sections or []) if s], 'action': action, 'ok': ok}

    # ------------------------------------------------------------------ answers
    def _slips(self, week):
        P = self.env['mp.predict']
        jobs = self.env['mp.job'].search([('stage', 'in', LIVE)])
        data = P._delivery(jobs)
        late = jobs.filtered(lambda j: data[j.id]['slip'] > 0)
        head = ''
        if week:
            today = P._today()
            due = late.filtered(lambda j: j.promised_date and (j.promised_date - today).days <= 7)
            passed = due.filtered(lambda j: j.promised_date < today)
            head = '%d orders due by the end of the next 7 days will miss their date; %d of them have already passed it. ' % (len(due), len(passed)) if due else ''
            late = due
        late = late.sorted(lambda j: -data[j.id]['slip'])
        if not late:
            return self._answer((head or '') + 'No open order is expected to miss its date.')
        top = late[0]
        text = head + 'The longest slip is %s for %s, %s: %s.' % (top.name, top.partner_id.name, many(data[top.id]['slip'], 'day'), data[top.id]['why'])
        return self._answer(text, [P.sec_delivery(late, True)])

    def _about_jobs(self, jobs, topic):
        P = self.env['mp.predict']
        live = jobs.filtered(lambda j: j.stage in LIVE)
        data = P._delivery(live)
        lines = []
        for j in jobs[:4]:
            if j.id in data:
                f = data[j.id]
                s = '%s for %s is in %s, day %d.' % (j.name, j.partner_id.name, STAGE_NAMES[j.stage], j.days_in_stage)
                s += ' Expected dispatch %s, %s.' % (P._d(f['date']), '%s after the promised date' % many(f['slip'], 'day') if f['slip'] else 'within the promised date')
                s += ' Reason: %s.' % f['why']
            else:
                s = '%s for %s is %s.' % (j.name, j.partner_id.name, STAGE_NAMES[j.stage].lower())
                if j.dispatch_date:
                    s += ' It left on %s.' % P._d(j.dispatch_date)
            if topic == 'cash' and P._money():
                s += ' Received %s of %s.' % (inr(j.received), inr(j.total))
            if topic == 'cost' and P._money():
                s += ' Margin %.1f%% against %.1f%% quoted. %s' % (j.expected_margin_pct, j.quoted_margin_pct, ('Over: %s.' % j.erosion_reason) if j.erosion_reason else '')
            lines.append(s)
        cells = [P._row([j.name, j.partner_id.name, j.summary or '', STAGE_NAMES[j.stage], P._d(j.promised_date), j.blocker or 'Moving'], j) for j in jobs]
        return self._answer(' '.join(lines), [P._sec('jobs', 'Orders', '', ['Works order', 'Customer', 'Pumps', 'Stage', 'Promised', 'What is stopping it'], cells)])

    def _about_cash(self):
        P = self.env['mp.predict']
        if not P._money():
            return self._answer('You do not have access to payment figures. Ask Accounts.')
        rows, total = [], 0
        for j in self.env['mp.job'].search([('stage', '!=', 'closed')]):
            due = j.advance_short if j.stage == 'order' else (j.dispatch_short if j.stage == 'released' else j.outstanding)
            if due > 1:
                total += due
                rows.append((due, P._row([j.name, j.partner_id.name, STAGE_NAMES[j.stage], inr(j.total), inr(j.received), inr(due)], j, 'red' if j.stage == 'released' else '')))
        rows = [r for _d, r in sorted(rows, key=lambda x: -x[0])]
        return self._answer('%s is due now from %d orders.' % (lakh(total), len(rows)),
                            [P._sec('cash', 'Payments due', '', ['Works order', 'Customer', 'Stage', 'Order value', 'Received', 'Due now'], rows)])

    def _about_load(self):
        P = self.env['mp.predict']
        rows = []
        for wc in self.env['mrp.workcenter'].search([]):
            wos = self.env['mrp.workorder'].search([('workcenter_id', '=', wc.id), ('state', 'not in', ('done', 'cancel'))])
            hrs = sum(max(w.duration_expected - w.duration, 0) for w in wos) / 60.0
            run = wos.filtered(lambda w: w.state == 'progress')
            rows.append((hrs, wc, P._row([wc.name, str(len(wos)), '%.1f' % hrs, '%.1f' % (hrs / 8), run[:1].mp_partner_id.name or 'Idle'], wc, 'amber' if hrs > 24 else '')))
        rows.sort(key=lambda r: -r[0])
        top = rows[0]
        return self._answer('%s has the longest queue: %.1f hours, about %.1f working days of one shift.' % (top[1].name, top[0], top[0] / 8),
                            [P._sec('load', 'Machine queue', '', ['Machine', 'Job cards', 'Hours left', 'Days, one shift', 'Running now'], [r[2] for r in rows])])

    def _about_test(self):
        P = self.env['mp.predict']
        units = self.env['mp.job.unit'].search([('job_id.stage', '=', 'testing')])
        fail, pend = units.filtered(lambda u: u.test_result == 'fail'), units.filtered(lambda u: u.test_result == 'pending')
        rows = [P._row([u.serial, u.job_id.partner_id.name, dict(u._fields['test_result'].selection)[u.test_result], u.fail_reason or ''], u.job_id, 'red' if u.test_result == 'fail' else '') for u in fail | pend]
        return self._answer('%s failed the performance test. Waiting for the test: %d.' % (many(len(fail), 'pump'), len(pend)), [P._sec('test', 'Test bed', '', ['Serial', 'Customer', 'Result', 'Reason'], rows)])

    def _about_drawing(self):
        P = self.env['mp.predict']
        docs = self.env['mp.job.document'].search([('state', '!=', 'approved'), ('job_id.stage', 'in', ('order', 'design'))])
        wait = docs.filtered(lambda d: d.state == 'submitted').sorted(lambda d: -d.days_with_customer)
        rows = [P._row([d.name, d.job_id.name, d.job_id.partner_id.name, dict(d._fields['state'].selection)[d.state], str(d.days_with_customer or '')], d.job_id, 'red' if d.late else '')
                for d in wait | (docs - wait)]
        text = 'Drawings with customers: %d. Still with us: %d.' % (len(wait), len(docs - wait))
        if wait:
            text += ' The oldest is %s for %s, %d days.' % (wait[0].name, wait[0].job_id.partner_id.name, wait[0].days_with_customer)
        return self._answer(text, [P._sec('drawing', 'Drawings open', '', ['Drawing', 'Works order', 'Customer', 'State', 'Days with customer'], rows)])

    def _about_service(self):
        P = self.env['mp.predict']
        if not self.env['mp.ticket'].has_access('read'):
            return self._answer('You do not have access to service tickets. Ask the Service Head.')
        t = self.env['mp.ticket'].search([('state', 'not in', ('resolved', 'closed'))])
        rows = [P._row([x.name, x.partner_id.name, x.asset_id.name, dict(x._fields['priority'].selection)[x.priority], x.engineer_id.name or 'Not assigned', (x.complaint or '')[:90]], x, 'red' if x.past_sla else '') for x in t]
        return self._answer('Open service tickets: %d. Past the response time: %d.' % (len(t), len(t.filtered('past_sla'))),
                            [P._sec('service', 'Open tickets', '', ['Ticket', 'Customer', 'Pump', 'Priority', 'Engineer', 'Complaint'], rows)])

    def _about_sales(self):
        P = self.env['mp.predict']
        if not self.env['sale.order'].has_access('read'):
            return self._answer('You do not have access to sales orders.')
        first = P._today().replace(day=1)
        so = self.env['sale.order'].search([('state', '=', 'sale'), ('date_order', '>=', first)])
        q = self.env['sale.order'].search([('state', 'in', ('draft', 'sent'))])
        money = P._money()
        rows = [P._row([o.name, o.partner_id.name, P._d(o.date_order), inr(o.amount_untaxed) if money else '', 'Order' if o.state == 'sale' else 'Quotation'], o) for o in so | q]
        val = ', %s' % lakh(sum(so.mapped('amount_untaxed'))) if money else ''
        return self._answer('%d orders booked this month%s. %d quotations are open.' % (len(so), val, len(q)), [P._sec('sales', 'Orders and quotations', '', ['Number', 'Customer', 'Date', 'Value', 'Type'], rows)])

    # ------------------------------------------------------------------ commands: shown first, done only after a click
    def _command(self, text, jobs):
        job = jobs[:1]
        create = re.search(r'\b(create|make|raise|bana|banao|bana do|open)\b', text)
        if create and re.search(r'\brfqs?\b', text):
            if not job:
                return self._answer('Which order? Name the customer or the works order.', ok=False)
            todo = job.material_ids.filtered(lambda m: m.source == 'buy' and not m.purchase_line_id)
            if not todo:
                return self._answer('Every material to buy for %s already has a purchase order.' % job.name)
            return self._answer('%s for %s has %s without a purchase order: %s.' % (job.name, job.partner_id.name, many(len(todo), 'material'), ', '.join(todo.mapped('product_id.display_name'))),
                                action={'key': 'rfq', 'id': job.id, 'label': 'Create RFQs for %s' % job.name})
        if job and re.search(r'\b(move|aage|next stage)\b', text) and re.search(r'stage|aage|move', text):
            if job.blocker:
                return self._answer('%s cannot leave %s yet: %s.' % (job.name, STAGE_NAMES[job.stage], job.blocker))
            return self._answer('%s is clear to move from %s to %s.' % (job.name, STAGE_NAMES[job.stage], job.next_stage_name),
                                action={'key': 'next', 'id': job.id, 'label': 'Move %s to %s' % (job.name, job.next_stage_name)})
        if job and re.search(r'\b(remind|reminder|follow up|followup|yaad)\b', text):
            who = job.user_id.name or self.env.user.name
            return self._answer('I can put a follow up on %s for %s, due tomorrow.' % (job.name, who), action={'key': 'remind', 'id': job.id, 'label': 'Add follow up for %s' % who})
        return None

    @api.model
    def run(self, key, rec_id):
        """Runs as the signed-in user, through the same buttons and gates as the screens."""
        need(self.env, 'ochre_malharpumps.group_user', 'use this command')
        job = self.env['mp.job'].browse(rec_id).exists()
        if not job:
            raise UserError(self.env._('This works order no longer exists.'))
        if key == 'rfq':
            before = job.sudo().purchase_ids
            job.action_create_rfqs()
            job.invalidate_recordset()
            made = job.sudo().purchase_ids - before
            return self._answer('Created %s for %s.' % (', '.join('%s (%s)' % (p.name, p.partner_id.name) for p in made), job.name))
        if key == 'next':
            job.action_next_stage()
            return self._answer('%s is now in %s.' % (job.name, STAGE_NAMES[job.stage]))
        if key == 'remind':
            job.activity_schedule('mail.mail_activity_data_todo', summary='Follow up %s' % job.partner_id.name, user_id=(job.user_id or self.env.user).id,
                                  date_deadline=fields.Date.add(fields.Date.context_today(self), days=1))
            return self._answer('Follow up added on %s.' % job.name)
        raise UserError(self.env._('Unknown command.'))
