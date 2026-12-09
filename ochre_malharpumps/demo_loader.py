"""Demo scenario for Pump Works (Malhar Pumps). Load, unload, is_loaded.

Every record moves through the same button methods the users press, as the user who owns the step,
so the scenario proves the gates. Dates are relative to today and backdated after each move.
"""
import logging
from datetime import datetime, time, timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields

from .hooks import gstin

_logger = logging.getLogger(__name__)

TRACKED = ['res.partner', 'product.supplierinfo', 'crm.lead', 'sale.order', 'mp.job', 'purchase.order',
           'mrp.production', 'stock.picking', 'stock.move', 'stock.quant', 'account.move', 'account.payment',
           'mp.asset', 'mp.ticket', 'mp.amc', 'mp.gate.override', 'mail.activity']

# key: name, city, state xmlid suffix, GST state code, PAN body (placeholder)
CUSTOMERS = {
    'kalupur': ('Kalupur Logistics Park LLP', 'Ahmedabad', 'gj', '24', 'AAKFK0001A'),
    'unjha': ('Unjha Spice Processors LLP', 'Unjha', 'gj', '24', 'AAKFU0002B'),
    'pune': ('Pune Paints and Pigments Pvt Ltd', 'Pune', 'mh', '27', 'AACCP0003C'),
    'narmada': ('Narmada Agro Chemicals Ltd', 'Bharuch', 'gj', '24', 'AACCN0004D'),
    'sabarmati': ('Sabarmati Dairy Foods Pvt Ltd', 'Anand', 'gj', '24', 'AACCS0005E'),
    'saurashtra': ('Saurashtra Life Sciences Pvt Ltd', 'Rajkot', 'gj', '24', 'AACCS0006F'),
    'riverfront': ('Riverfront Heights Developers', 'Surat', 'gj', '24', 'AAKFR0007G'),
    'ambica': ('Shree Ambica Distilleries Pvt Ltd', 'Kolhapur', 'mh', '27', 'AACCS0008H'),
    'alnoor': ('Al Noor Industrial Trading LLC', 'Dubai', False, False, False),
    'malwa': ('Malwa Water Services Pvt Ltd', 'Indore', 'mp', '23', 'AACCM0009J'),
    'vapi': ('Vapi Textile Processors Pvt Ltd', 'Vapi', 'gj', '24', 'AACCV0010K'),
    'tapi': ('Tapi Steel Re-rollers Pvt Ltd', 'Surat', 'gj', '24', 'AACCT0011L'),
    'sanand': ('Sanand Auto Components Pvt Ltd', 'Sanand', 'gj', '24', 'AACCS0012M'),
    'gandhinagar': ('Gandhinagar Pharma Park Association', 'Gandhinagar', 'gj', '24', 'AAATG0013N'),
    'dahej': ('Dahej Tank Terminals Pvt Ltd', 'Bharuch', 'gj', '24', 'AACCD0014P'),
    'morbi': ('Morbi Ceramic Glaze Works', 'Morbi', 'gj', '24', 'AAKFM0015Q'),
    'jamnagar': ('Jamnagar Salt and Chemicals Pvt Ltd', 'Jamnagar', 'gj', '24', 'AACCJ0016R'),
    'udaipur': ('Mewar Effluent Services Pvt Ltd', 'Udaipur', 'rj', '08', 'AACCM0017S'),
    'nashik': ('Nashik Wine Estates Pvt Ltd', 'Nashik', 'mh', '27', 'AACCN0018T'),
    'bhuj': ('Bhuj Township Developers', 'Bhuj', 'gj', '24', 'AAKFB0019U'),
}

VENDORS = {
    'rajkot': ('Rajkot Castings Foundry', 'Rajkot', 'gj', '24', 'AAKFR0101A'),
    'vatva': ('Vatva Precision Foundry', 'Ahmedabad', 'gj', '24', 'AAKFV0102B'),
    'poly': ('Naroda Polymers', 'Ahmedabad', 'gj', '24', 'AAKFN0103C'),
    'gear': ('Kathwada Gear Works', 'Ahmedabad', 'gj', '24', 'AAKFK0104D'),
    'steel': ('Gujarat Steel Traders', 'Ahmedabad', 'gj', '24', 'AAKFG0105E'),
    'seal': ('Seal Tech Engineering', 'Vadodara', 'gj', '24', 'AAKFS0106F'),
    'motors': ('Odhav Electric Motors Pvt Ltd', 'Ahmedabad', 'gj', '24', 'AACCO0107G'),
    'engines': ('Kolhapur Diesel Engines Pvt Ltd', 'Kolhapur', 'mh', '27', 'AACCK0108H'),
    'fab': ('Changodar Fabricators', 'Changodar', 'gj', '24', 'AAKFC0109J'),
    'panels': ('Naroda Panel Works', 'Ahmedabad', 'gj', '24', 'AAKFN0110K'),
    'flow': ('Electro Flow Sensors Pvt Ltd', 'Pune', 'mh', '27', 'AACCE0111L'),
    'brass': ('Jamnagar Brass Components', 'Jamnagar', 'gj', '24', 'AAKFJ0112M'),
}

# component code: [(vendor, price, delay days)]  first vendor is the default
SUPPLY = {
    'C-SS-CAS25': [('rajkot', 4200, 18), ('vatva', 4600, 14)],
    'C-SS-IMP25': [('rajkot', 1900, 18), ('vatva', 2080, 14)],
    'C-SS-CAS50': [('rajkot', 9800, 18), ('vatva', 10700, 14)],
    'C-SS-IMP50': [('rajkot', 4100, 18), ('vatva', 4480, 14)],
    'C-SS-STG': [('rajkot', 38000, 25)],
    'C-CI-CAS100': [('vatva', 21000, 20)],
    'C-BR-IMP100': [('vatva', 14500, 20)],
    'C-CI-CAS80': [('vatva', 12500, 15)],
    'C-CI-IMP80': [('vatva', 5200, 15)],
    'C-PP-CAS40': [('poly', 3400, 12)],
    'C-PP-IMP40': [('poly', 1600, 12)],
    'C-GEAR25': [('gear', 6500, 10)],
    'C-SHAFT': [('steel', 1800, 5)],
    'C-SEAL-SIC': [('seal', 6270, 21)],
    'C-SEAL-CAR': [('seal', 1450, 10)],
    'C-BRG': [('steel', 850, 3)],
    'C-MOT-2.2': [('motors', 11500, 10)],
    'C-MOT-3.7': [('motors', 16200, 10)],
    'C-MOT-5.5': [('motors', 21000, 12)],
    'C-MOT-5.5FLP': [('motors', 46000, 25)],
    'C-MOT-7.5': [('motors', 26500, 12)],
    'C-MOT-15': [('motors', 52000, 15)],
    'C-MOT-22': [('motors', 78000, 18)],
    'C-MOT-55': [('motors', 205000, 30)],
    'C-DSL-75': [('engines', 485000, 35)],
    'C-BASE': [('fab', 3200, 7)],
    'C-SKID': [('fab', 145000, 25)],
    'C-PANEL-FF': [('panels', 85000, 21)],
    'C-AIRMOT': [('motors', 9500, 10)],
    'C-TUBE-BDP': [('steel', 2600, 5)],
    'C-EMF-TUBE': [('flow', 21000, 21)],
    'C-EMF-TX': [('flow', 14500, 21)],
    'C-WM-BODY': [('brass', 620, 7)],
    'C-FAST': [('steel', 300, 3)],
}


def _ids(env, model):
    return env[model].sudo().with_context(active_test=False).search([], order='id desc', limit=1).id or 0


def is_loaded(env):
    return bool(env['mp.demo.record'].sudo().search_count([]))


def load(env):
    if is_loaded(env) or env['mp.job'].sudo().search_count([]):
        return False
    before = {m: _ids(env, m) for m in TRACKED}
    Demo(env).run()
    rows = []
    for m in TRACKED:
        new = env[m].sudo().with_context(active_test=False).search([('id', '>', before[m])])
        rows += [{'res_model': m, 'res_id': i} for i in new.ids]
    env['mp.demo.record'].sudo().create(rows)
    env['mail.mail'].sudo().search([('state', 'in', ('outgoing', 'exception'))]).unlink()
    _logger.info('Pump Works demo loaded: %d records tracked', len(rows))
    return True


class Demo:
    def __init__(self, env):
        self.env = env(su=True)
        self.today = fields.Date.context_today(env['res.users'])
        Users = self.env['res.users'].with_context(active_test=False)
        self.u = {u.login: u for u in Users.search([('login', 'in', [
            'gaurang', 'anu', 'hitesh', 'kunal', 'riya', 'nirav', 'bhavin', 'jigar', 'mehul', 'dharmesh', 'ramesh',
            'vipul', 'ketan', 'hardik', 'paresh', 'hetal', 'chirag', 'mitesh', 'sagar'])])}
        self.cust, self.vend = {}, {}
        self.models = {m.code: m for m in self.env['mp.pump.model'].search([])}
        self.prod = {p.default_code: p for p in self.env['product.product'].search([('default_code', '!=', False)])}
        self.jobs = {}

    # ---------------------------------------------------------------- helpers
    def d(self, days_ago):
        return self.today - timedelta(days=days_ago)

    def dt(self, days_ago, hour=11):
        return datetime.combine(self.d(days_ago), time(hour, 0))

    def sql(self, query, args):
        self.env.flush_all()
        self.env.cr.execute(query, args)
        self.env.invalidate_all()

    def as_(self, login):
        return self.env(user=self.u[login].id, su=False)

    def _partner(self, spec, i, supplier=False):
        name, city, st, code, pan = spec
        vals = {'name': name, 'is_company': True, 'city': city, 'street': 'Plot %d, Industrial Area' % (10 + i),
                'email': 'accounts%02d.%s@example.com' % (i, 'vendor' if supplier else 'customer'),
                'phone': '+91 00000 %05d' % (500 + i + (100 if supplier else 0))}
        if st:
            vals.update({'country_id': self.env.ref('base.in').id, 'state_id': self.env.ref('base.state_in_%s' % st).id,
                         'vat': gstin(code, pan)})
        else:
            vals.update({'country_id': self.env.ref('base.ae').id, 'phone': '+971 00 000 0000'})
        if supplier:
            vals['supplier_rank'] = 1
        else:
            vals['customer_rank'] = 1
        p = self.env['res.partner'].create(vals)
        if not supplier and st:
            self.env['res.partner'].create({'name': 'Purchase Manager', 'parent_id': p.id, 'type': 'contact',
                                            'email': 'buyer%02d@example.com' % i, 'phone': '+91 00000 %05d' % (700 + i)})
        return p

    def setup_partners(self):
        for i, (k, spec) in enumerate(CUSTOMERS.items()):
            self.cust[k] = self._partner(spec, i)
        for i, (k, spec) in enumerate(VENDORS.items()):
            self.vend[k] = self._partner(spec, i, supplier=True)
        Info = self.env['product.supplierinfo']
        for code, offers in SUPPLY.items():
            for seq, (v, price, delay) in enumerate(offers):
                Info.create({'partner_id': self.vend[v].id, 'product_tmpl_id': self.prod[code].product_tmpl_id.id,
                             'price': price, 'delay': delay, 'sequence': seq + 1, 'min_qty': 0})

    def opening_stock(self):
        loc = self.env.ref('stock.stock_location_stock')
        Quant = self.env['stock.quant'].with_context(inventory_mode=True)
        quants = Quant
        for code, qty in (('C-SHAFT', 60), ('C-BRG', 60), ('C-FAST', 200), ('C-TUBE-BDP', 45), ('C-WM-BODY', 120)):
            quants |= Quant.create({'product_id': self.prod[code].id, 'location_id': loc.id, 'inventory_quantity': qty})
        quants.action_apply_inventory()

    # ---------------------------------------------------------------- sales
    def lead(self, cust, user, name, model=None, qty=1, flow=0, head=0, app='process', liquid='Water', days=10, stage=None,
             install=False, tpi=False, export=False, revenue=0, temp=30, sg=1.0, visc=1.0, moc=''):
        lead = self.as_(user)['crm.lead'].create({
            'name': name, 'partner_id': self.cust[cust].id, 'type': 'opportunity', 'user_id': self.u[user].id,
            'mp_application': app, 'mp_liquid': liquid, 'mp_flow': flow, 'mp_head': head, 'mp_qty': qty,
            'mp_temp': temp, 'mp_sg': sg, 'mp_viscosity': visc, 'mp_moc': moc,
            'mp_install': install, 'mp_tpi': tpi, 'mp_export': export,
            'expected_revenue': revenue or (self.models[model].list_price * qty if model else 0),
        })
        if model and flow:
            lead.action_mp_select_model()
            if lead.mp_model_id.code != model:
                lead.sudo().mp_model_id = self.models[model]
        elif model:
            lead.sudo().mp_model_id = self.models[model]
        if stage:
            st = self.env['crm.stage'].search([('name', 'ilike', stage)], limit=1)
            if st:
                lead.sudo().stage_id = st
        self.sql('UPDATE crm_lead SET create_date=%s, date_open=%s WHERE id=%s', (self.dt(days), self.dt(days), lead.id))
        return lead

    def order(self, key, cust, user, lines, days, lead=None, install=False, tpi=False, export=False, promised=None,
              discount=0.0, confirm=True):
        """lines: [(model code, qty)]. days: order placed this many days ago."""
        env = self.as_(user)
        so = env['sale.order'].create({
            'partner_id': self.cust[cust].id, 'user_id': self.u[user].id, 'opportunity_id': lead.id if lead else False,
            'mp_install': install, 'mp_tpi': tpi, 'mp_export': export,
            'mp_tpi_agency': 'TAC approved fire consultant' if tpi else False,
            'mp_promised_date': self.d(days) + timedelta(days=promised) if promised else False,
            'order_line': [(0, 0, {'product_id': self.models[c].product_id.id, 'product_uom_qty': q, 'discount': discount})
                           for c, q in lines],
        })
        if not confirm:
            self.sql('UPDATE sale_order SET date_order=%s, create_date=%s WHERE id=%s', (self.dt(days), self.dt(days), so.id))
            return so
        so.action_confirm()
        job = so.sudo().mp_job_ids
        self.sql('UPDATE sale_order SET date_order=%s, create_date=%s WHERE id=%s', (self.dt(days), self.dt(days), so.id))
        for ms in job.milestone_ids:
            if ms.kind == 'advance':
                ms.due_date = self.d(days - 7)
            elif ms.kind == 'dispatch':
                ms.due_date = job.promised_date
            else:
                ms.due_date = job.promised_date + timedelta(days=30)
        job.sudo().with_context(mp_stage_move=True).write({'order_date': self.d(days), 'stage_date': self.d(days)})
        self.jobs[key] = job
        return job

    def pay(self, job, kind, days, share=1.0, ref=None):
        ms = job.milestone_ids.filtered(lambda m: m.kind == kind)[:1]
        amount = round(ms.balance * share) if share != 1.0 else ms.balance
        job.with_env(self.as_('hetal'))._record_receipt(ms, amount, self.d(days), ref or 'UTR%09d' % (job.id * 1000 + ms.id))

    def move(self, job, login, days):
        job.with_env(self.as_(login)).action_next_stage()
        job.sudo().with_context(mp_stage_move=True).write({'stage_date': self.d(days)})

    def override(self, job, days, reason):
        job.with_env(self.as_('gaurang'))._override_move(reason)
        job.sudo().with_context(mp_stage_move=True).write({'stage_date': self.d(days)})
        ov = job.override_ids[:1]
        self.sql('UPDATE mp_gate_override SET date=%s WHERE id=%s', (self.dt(days), ov.id))

    # ---------------------------------------------------------------- engineering
    def drawings(self, job, sent_days, approved_days=None, keep=None, comments=None):
        """Send every drawing sent_days ago; approve approved_days ago except names in keep (left with customer)."""
        job.sudo().engineer_id = self.u['jigar']
        keep = keep or []
        for doc in job.document_ids:
            doc.with_env(self.as_('jigar')).action_submit()
            doc.sudo().submitted_date = self.d(sent_days)
            if doc.doc_type in keep:
                continue
            if comments and doc.doc_type in comments:
                doc.with_env(self.as_('jigar')).action_comments()
                doc.with_env(self.as_('jigar')).action_submit()
                doc.sudo().submitted_date = self.d(comments[doc.doc_type])
            if approved_days is not None:
                doc.with_env(self.as_('bhavin')).action_approve()
                doc.sudo().approved_date = self.d(approved_days)

    # ---------------------------------------------------------------- purchase
    def buy(self, job, days, codes=None, vendor_over=None, recv=None, skip=(), confirm=True):
        """Raise POs for the job's materials (or only codes), days ago. recv: {vendor key: days ago received, or None}."""
        vendor_over = vendor_over or {}
        recv = recv or {}
        mats = job.material_ids.filtered(lambda m: m.source == 'buy' and not m.purchase_line_id
                                         and m.product_id.default_code not in skip
                                         and (codes is None or m.product_id.default_code in codes))
        by_vendor = {}
        for m in mats:
            code = m.product_id.default_code
            vkey = vendor_over.get(code) or SUPPLY[code][0][0]
            by_vendor.setdefault(vkey, self.env['mp.job.material'])
            by_vendor[vkey] |= m
        pos = self.env['purchase.order']
        for vkey, lines in by_vendor.items():
            delay = max(dict((v, dl) for v, p, dl in SUPPLY[l.product_id.default_code]).get(vkey, 14) for l in lines)
            env = self.as_('dharmesh')
            po = env['purchase.order'].create({
                'partner_id': self.vend[vkey].id, 'origin': job.name, 'mp_job_id': job.id,
                'order_line': [(0, 0, {'product_id': l.product_id.id, 'product_qty': l.qty,
                                       'price_unit': dict((v, p) for v, p, dl in SUPPLY[l.product_id.default_code]).get(vkey),
                                       'date_planned': self.dt(days - delay)}) for l in lines],
            })
            for l, pl in zip(lines, po.order_line):
                l.sudo().purchase_line_id = pl
            if confirm:
                po.button_confirm()
                if po.state == 'to approve':
                    approver = 'gaurang' if po.amount_untaxed > 1000000 else 'mehul'
                    po.with_env(self.as_(approver)).button_approve()
            self.sql('UPDATE purchase_order SET date_order=%s, date_approve=%s, create_date=%s WHERE id=%s',
                                (self.dt(days), self.dt(days), self.dt(days), po.id))
            self.sql('UPDATE purchase_order_line SET date_planned=%s WHERE order_id=%s', (self.dt(days - delay), po.id))
            po.invalidate_recordset()
            po.order_line.invalidate_recordset()
            if confirm and recv.get(vkey) is not None:
                self.receive(po, recv[vkey])
            pos |= po
        return pos

    def validate(self, picking, days, login='dharmesh'):
        picking = picking.with_env(self.as_(login))
        if picking.state == 'draft':
            picking.action_confirm()
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
            move.picked = True
        res = picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
        if isinstance(res, dict) and res.get('res_model'):
            wiz = self.env[res['res_model']].with_context(res.get('context', {})).create({})
            if hasattr(wiz, 'process'):
                wiz.process()
        when = self.dt(days, 16)
        self.sql('UPDATE stock_picking SET date_done=%s, scheduled_date=%s WHERE id=%s', (when, when, picking.id))
        self.sql('UPDATE stock_move SET date=%s WHERE picking_id=%s', (when, picking.id))
        self.sql('UPDATE stock_move_line SET date=%s WHERE picking_id=%s', (when, picking.id))
        picking.invalidate_recordset()

    def receive(self, po, days):
        for picking in po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')):
            self.validate(picking, days)
        self.sql('UPDATE purchase_order SET effective_date=%s WHERE id=%s', (self.dt(days, 16), po.id))

    def receive_all(self, job, floor, but=()):
        """Receive each PO on its promised date (Rajkot about 12 days after), never later than floor days ago."""
        for po in job.purchase_ids.filtered(lambda p: p.state == 'purchase'):
            vkey = [k for k, v in self.vend.items() if v == po.partner_id][0]
            if vkey in but:
                continue
            planned = min((self.today - l.date_planned.date()).days for l in po.order_line)
            days = planned - (12 if vkey == 'rajkot' else 0)
            self.receive(po, max(days, floor))

    # ---------------------------------------------------------------- production and test
    def produce(self, job, start_days, done_days=None, ticks=None):
        """Move into production start_days ago; finish MOs done_days ago. ticks: how many checks to tick (all if done)."""
        self.move(job, 'dharmesh', start_days)
        for mo in job.production_ids:
            self.sql('UPDATE mrp_production SET date_start=%s WHERE id=%s', (self.dt(start_days, 9), mo.id))
        checks = job.production_check_ids
        n = len(checks) if done_days is not None else (ticks or 0)
        for c in checks[:n]:
            c.with_env(self.as_('vipul')).action_toggle()
            c.sudo().done_date = self.d(done_days if done_days is not None else start_days - 1)
        if done_days is None:
            return
        for mo in job.production_ids:
            mo = mo.with_env(self.as_('vipul'))
            mo.action_assign()
            mo.qty_producing = mo.product_qty
            mo._set_qty_producing()
            for mv in mo.move_raw_ids:
                mv.picked = True
            res = mo.button_mark_done()
            if isinstance(res, dict) and res.get('res_model'):
                wiz = self.env[res['res_model']].with_context(res.get('context', {}))
                rec = wiz.create({})
                for meth in ('action_confirm', 'process'):
                    if hasattr(rec, meth):
                        getattr(rec, meth)()
                        break
            when = self.dt(done_days, 17)
            self.sql('UPDATE mrp_production SET date_finished=%s WHERE id=%s', (when, mo.id))
            self.sql('UPDATE stock_move SET date=%s WHERE raw_material_production_id=%s OR production_id=%s', (when, mo.id, mo.id))
        self.move(job, 'vipul', done_days)

    def test(self, job, days, fail=None, tpi_days=None, release_days=None):
        """Enter readings as the QC inspector. fail: {unit index: dict of readings overriding the good ones}."""
        fail = fail or {}
        for i, unit in enumerate(job.unit_ids):
            m = unit.model_id
            if m.is_meter:
                vals = {'meter_error': 0.21 + (i % 4) * 0.07 if m.category == 'flowmeter' else 0.9 + (i % 5) * 0.15}
            else:
                q, h = unit.rated_flow, unit.rated_head
                k = (i % 5)
                shut = round(h * (1.22 + 0.01 * k), 1)
                vals = {'test_flow': round(q * (1.01 + 0.005 * k), 1), 'test_head': round(h * (1.012 + 0.004 * k), 1),
                        'shutoff_head': shut, 'hydro_pressure': round(1.5 * shut / 10 + 0.5, 1), 'hydro_minutes': 15}
                hyd = 9.81 * vals['test_flow'] * vals['test_head'] / 3600
                vals['test_power_kw'] = round(hyd / ((m.efficiency + 0.5 - 0.3 * k) / 100), 2) if m.efficiency else 0
                if m.category == 'fire':
                    vals['head_150'] = round(h * (0.71 + 0.01 * k), 1)
            vals.update(fail.get(i, {}))
            unit.with_env(self.as_('hardik')).write(vals)
            unit.with_env(self.as_('hardik')).action_record_test()
            unit.sudo().test_date = self.d(days)
        if tpi_days is not None and job.tpi_required:
            job.with_env(self.as_('hardik')).action_record_tpi()
            job.sudo().write({'tpi_date': self.d(tpi_days), 'tpi_by': 'TAC approved fire consultant'})
        if release_days is not None:
            self.move(job, 'ketan', release_days)

    def dispatch(self, job, days, delivered=None, lr=None):
        vals = {'lr_number': lr or 'LR/%06d' % (480000 + job.id * 37), 'transporter': 'VRL Logistics' if job.id % 2 else 'Gati Surface',
                'vehicle_no': 'GJ 01 XX %04d' % (1000 + job.id * 7), 'dispatch_date': self.d(days)}
        if job.export:
            vals.update({'shipping_bill': 'SB/%07d' % (3100000 + job.id), 'transporter': 'Mundra port, sea freight'})
        else:
            vals['eway_bill'] = '%012d' % (271000000000 + job.id * 13)
        job.with_env(self.as_('dharmesh')).write(vals)
        return vals

    def go_dispatch(self, job, days, override=None, delivered=None):
        self.dispatch(job, days)
        if override:
            self.override(job, days, override)
        else:
            self.move(job, 'dharmesh', days)
        for inv in job.sale_id.invoice_ids:
            self.sql('UPDATE account_move SET invoice_date=%s, date=%s WHERE id=%s', (self.d(days), self.d(days), inv.id))
            self.sql('UPDATE account_move_line SET date=%s, date_maturity=%s WHERE move_id=%s',
                                (self.d(days), self.d(days - 30), inv.id))
            self.sql('UPDATE account_move SET invoice_date_due=%s WHERE id=%s', (self.d(days - 30), inv.id))
            inv.invalidate_recordset()
        for p in job.sale_id.picking_ids:
            when = self.dt(days, 15)
            self.sql('UPDATE stock_picking SET date_done=%s, scheduled_date=%s WHERE id=%s', (when, when, p.id))
            self.sql('UPDATE stock_move SET date=%s WHERE picking_id=%s', (when, p.id))
        if delivered is not None:
            job.sudo().delivered_date = self.d(delivered)

    def commission(self, job, ready_days, done_days, close_days):
        job.sudo().site_ready = True
        self.move(job, 'mitesh', ready_days)
        for c in job.commissioning_check_ids:
            c.with_env(self.as_('mitesh')).action_toggle()
            c.sudo().done_date = self.d(done_days)
        job.with_env(self.as_('mitesh')).write({'commissioning_date': self.d(done_days)})
        self.move(job, 'chirag', close_days)

    def full(self, key, cust, user, lines, order_days, dispatch_days, install=False, commission_days=None, close_days=None,
             tpi=False, export=False, vendor_over=None, pay_rest=True, override=None, delivered_after=3):
        """A works order run end to end in the past."""
        span = order_days - dispatch_days
        job = self.order(key, cust, user, lines, order_days, install=install, tpi=tpi, export=export, promised=span + 3)
        self.pay(job, 'advance', order_days - 2)
        self.move(job, 'hitesh' if user != 'nirav' else 'nirav', order_days - 3)
        self.drawings(job, order_days - 4, order_days - 9)
        self.move(job, 'bhavin', order_days - 10)
        self.buy(job, order_days - 11, vendor_over=vendor_over)
        self.receive_all(job, dispatch_days + 10)
        start = dispatch_days + 9
        self.produce(job, start, done_days=dispatch_days + 4)
        self.test(job, dispatch_days + 3, tpi_days=dispatch_days + 2 if tpi else None, release_days=dispatch_days + 2)
        if pay_rest and not override:
            self.pay(job, 'dispatch', dispatch_days + 1)
        self.go_dispatch(job, dispatch_days, override=override, delivered=dispatch_days - delivered_after)
        if install and commission_days is not None:
            self.commission(job, commission_days + 2, commission_days, close_days if close_days is not None else commission_days)
            if pay_rest:
                self.pay(job, 'commissioning', commission_days - 20)
        elif close_days is not None:
            self.move(job, 'mitesh', close_days)
            job.sudo().closed_date = self.d(close_days)
        return job

    # ---------------------------------------------------------------- service
    def ticket(self, asset, ttype, priority, hours_ago, complaint, engineer=None, state='new', resolution=None, root=None):
        t = self.as_('chirag')['mp.ticket'].create({'asset_id': asset.id, 'ticket_type': ttype, 'priority': priority,
                                                     'complaint': complaint, 'engineer_id': self.u[engineer].id if engineer else False})
        if engineer and state != 'new':
            t.with_env(self.as_('chirag')).action_assign()
        if state in ('in_progress', 'resolved', 'closed'):
            t.with_env(self.as_(engineer)).action_start()
        if state in ('resolved', 'closed'):
            t.with_env(self.as_(engineer)).write({'resolution': resolution, 'root_cause': root})
            t.with_env(self.as_(engineer)).action_resolve()
        if state == 'closed':
            t.with_env(self.as_('chirag')).action_close()
        opened = fields.Datetime.now() - timedelta(hours=hours_ago)
        self.sql('UPDATE mp_ticket SET opened_on=%s, create_date=%s WHERE id=%s', (opened, opened, t.id))
        if state in ('resolved', 'closed'):
            self.sql('UPDATE mp_ticket SET resolved_on=%s WHERE id=%s', (opened + timedelta(hours=20), t.id))
        t.invalidate_recordset()
        t._compute_deadline()
        return t

    def amc(self, cust, assets, start_days, value, visits=4, next_visit_in=None):
        a = self.as_('chirag')['mp.amc'].create({'partner_id': self.cust[cust].id, 'date_start': self.d(start_days),
                                                 'date_end': self.d(start_days) + relativedelta(years=1) - timedelta(days=1),
                                                 'value': value, 'visits_per_year': visits})
        assets.sudo().write({'amc_id': a.id})
        a.with_env(self.as_('chirag')).action_start()
        if next_visit_in is not None:
            a.sudo().next_visit = self.today + timedelta(days=next_visit_in)
        return a

    # ---------------------------------------------------------------- the scenario
    def run(self):
        self.setup_partners()
        self.opening_stock()

        # ---------- history: closed orders, oldest first
        # Gandhinagar Pharma Park: fire pump set, commissioned two years ago, AMC running, preventive visit due
        g = self.full('gandhinagar', 'gandhinagar', 'hitesh', [('FFE-100', 1), ('FFD-100', 1), ('FJ-25', 1)], 790, 735,
                      install=True, commission_days=715, tpi=True)
        self.amc('gandhinagar', g.asset_ids, 200, 72000, visits=4, next_visit_in=10)

        # Tapi Steel: coolant pumps, Rajkot castings 16 days late, warranty ends in about 25 days
        self.full('tapi', 'tapi', 'kunal', [('CF-25', 6)], 575, 523, close_days=515)

        # Sanand Auto: multistage pumps, AMC up for renewal in 40 days, breakdown past SLA
        s = self.full('sanand', 'sanand', 'hitesh', [('MC-4', 2)], 470, 420, install=True, commission_days=405)
        s_amc = self.amc('sanand', s.asset_ids, 325, 38000, visits=4, next_visit_in=60)

        # Malwa: small water meter order, dispatched on credit by override, never paid
        self.full('malwa_old', 'malwa', 'riya', [('WM-15', 12)], 118, 82, pay_rest=False,
                  override='Malwa is a three year customer. Dispatch on 30 days credit, balance against invoice.')

        # Al Noor, Dubai: export drum pumps, paid before dispatch, closed
        self.full('alnoor', 'alnoor', 'nirav', [('BDP-1', 20)], 75, 22, export=True, close_days=8)

        # Malwa again: flowmeters and meters, dispatched on credit 52 days ago, unpaid
        self.full('malwa', 'malwa', 'riya', [('EMF-80', 6), ('WM-15', 12)], 96, 52, pay_rest=False,
                  override='Municipal project, payment through the contractor in 30 days. Approved to keep the account.')

        # Vapi: mud pumps dispatched with installation, site not ready, one wasted visit
        v = self.full('vapi', 'vapi', 'kunal', [('MSP-80', 3)], 80, 25, install=True)
        v.sudo().write({'site_ready': False, 'wasted_visits': 1, 'wasted_cost': 6500})
        v.message_post(body='Site visit on %s wasted: civil foundation not cured, suction line not laid. Cost of the visit ₹6,500.' % self.d(9))

        # ---------- live orders, from the end of the line back to the start
        # Shree Ambica: tested and released 16 days ago, balance not paid
        a = self.order('ambica', 'ambica', 'riya', [('CF-50', 4)], 60, promised=45)
        self.pay(a, 'advance', 57)
        self.move(a, 'hitesh', 56)
        self.drawings(a, 55, 48)
        self.move(a, 'bhavin', 47)
        self.buy(a, 46, vendor_over={'C-SS-CAS50': 'vatva', 'C-SS-IMP50': 'vatva'})
        self.receive_all(a, 31)
        self.produce(a, 30, done_days=20)
        self.test(a, 18, release_days=16)

        # Riverfront: fire pumps tested, third-party inspection not witnessed
        r = self.order('riverfront', 'riverfront', 'hitesh', [('FFE-100', 1), ('FJ-25', 1)], 70, install=True, tpi=True, promised=60)
        self.pay(r, 'advance', 66)
        self.move(r, 'hitesh', 65)
        self.drawings(r, 63, 52, comments={'pid': 58})
        self.move(r, 'bhavin', 51)
        self.buy(r, 50)
        self.receive_all(r, 22)
        self.produce(r, 21, done_days=11)
        self.test(r, 9)

        # Saurashtra: CF-25 x 10 in testing, unit 7 short on head (Rajkot impeller)
        sl = self.order('saurashtra', 'saurashtra', 'kunal', [('CF-25', 10)], 55, promised=50)
        self.pay(sl, 'advance', 53)
        self.move(sl, 'hitesh', 52)
        self.drawings(sl, 51, 45)
        self.move(sl, 'bhavin', 44)
        self.buy(sl, 43)
        self.receive_all(sl, 14)
        self.produce(sl, 13, done_days=4)
        bad = sl.unit_ids[6]
        self.test(sl, 3, fail={6: {'test_head': round(bad.rated_head * 0.93, 1)}})

        # Sabarmati: CF-50 x 8 in production, Vatva castings on time, promised in 5 days
        sb = self.order('sabarmati', 'sabarmati', 'riya', [('CF-50', 8)], 50, promised=55)
        self.pay(sb, 'advance', 48)
        self.move(sb, 'hitesh', 47)
        self.drawings(sb, 46, 40)
        self.move(sb, 'bhavin', 39)
        self.buy(sb, 38, vendor_over={'C-SS-CAS50': 'vatva', 'C-SS-IMP50': 'vatva'})
        self.receive_all(sb, 8)
        self.produce(sb, 6, ticks=4)

        # Narmada: material planning, Rajkot castings 12 days late, SiC seals not ordered
        n = self.order('narmada', 'narmada', 'kunal', [('PP-40', 4), ('FP-50', 2)], 40, promised=48)
        self.pay(n, 'advance', 38)
        self.move(n, 'hitesh', 37)
        self.drawings(n, 35, 26)
        self.move(n, 'bhavin', 25)
        self.buy(n, 24, skip=('C-SEAL-SIC',))
        self.receive_all(n, 1, but=('rajkot',))

        # Pune Paints: GA drawing with the customer 19 days
        pp = self.order('pune', 'pune', 'kunal', [('GP-25', 6)], 30, promised=40)
        self.pay(pp, 'advance', 27)
        self.move(pp, 'hitesh', 26)
        self.drawings(pp, 19, 15, keep=['ga_drawing'])

        # Unjha: advance in, ready to move to design
        u = self.order('unjha', 'unjha', 'riya', [('CF-50', 2)], 6, promised=35)
        self.pay(u, 'advance', 3)

        # Kalupur: fire pump set, order 18 days ago, advance not received
        k_lead = self.lead('kalupur', 'kunal', 'Fire pump room for warehouse block C', 'FFE-100', 1, 150, 75, 'fire',
                           'Water', days=40, install=True, tpi=True)
        k = self.order('kalupur', 'kalupur', 'kunal', [('FFE-100', 1), ('FFD-100', 1), ('FJ-25', 1)], 18, lead=k_lead,
                       install=True, tpi=True, promised=50)
        k.activity_schedule('mail.mail_activity_data_todo', date_deadline=self.d(4), summary='Follow up advance with Kalupur accounts',
                            user_id=self.u['kunal'].id)

        # ---------- open enquiries
        dj = self.lead('dahej', 'kunal', 'Fire water pumps for tank farm expansion', 'FFE-100', 1, 150, 75, 'fire', 'Water',
                       days=12, install=True, tpi=True, revenue=1587000)
        q = self.as_('kunal')['sale.order'].create({
            'partner_id': self.cust['dahej'].id, 'user_id': self.u['kunal'].id, 'opportunity_id': dj.id,
            'mp_install': True, 'mp_tpi': True, 'mp_tpi_agency': 'TAC approved fire consultant',
            'order_line': [(0, 0, {'product_id': self.models[c].product_id.id, 'product_uom_qty': 1, 'discount': 10.0})
                           for c in ('FFE-100', 'FFD-100', 'FJ-25')]})
        self.sql('UPDATE sale_order SET date_order=%s WHERE id=%s', (self.dt(2), q.id))
        self.lead('morbi', 'riya', 'Glaze transfer gear pumps', 'GP-25', 10, 3, 40, 'process', 'Ceramic glaze', days=9, sg=1.6, visc=180)
        self.lead('jamnagar', 'riya', 'Brine and acid transfer pumps', 'PP-40', 6, 12, 22, 'chemical', 'Hydrochloric acid 30%', days=7, sg=1.15)
        self.lead('udaipur', 'kunal', 'Effluent sump dewatering', 'MSP-80', 4, 60, 25, 'effluent', 'Effluent with solids', days=15)
        ns = self.lead('nashik', 'riya', 'Wine and must transfer pumps', 'CF-25', 12, 8, 24, 'dairy', 'Wine', days=20)
        ns_q = self.order('nashik_q', 'nashik', 'riya', [('CF-25', 12)], 14, lead=ns, confirm=False)
        ns_q.with_env(self.as_('riya')).action_quotation_sent()
        self.lead('bhuj', 'nirav', 'Bulk water meters and flowmeters for township', 'WM-15', 600, 0, 0, 'metering', 'Water', days=5,
                  revenue=600 * 1150 + 4 * 56000)

        # ---------- service
        # Sanand breakdown: critical, past SLA, assigned to Mitesh
        self.ticket(s.asset_ids[0], 'breakdown', 'critical', 9, 'Pump tripping on overload, discharge pressure dropped from 14 to 9 bar.',
                    engineer='mitesh', state='assigned')
        self.ticket(s.asset_ids[1], 'preventive', 'normal', 30 * 24, 'Quarterly visit: vibration, seal and bearing check.',
                    engineer='sagar', state='closed', resolution='Vibration 2.1 mm/s, seal dry, bearings greased.', root='Routine')
        # Gandhinagar: closed breakdown history (jockey running too often)
        self.ticket(g.asset_ids[2], 'breakdown', 'high', 60 * 24, 'Jockey pump starting every few minutes.', engineer='sagar',
                    state='closed', resolution='Leaking hydrant valve on line 3 found and replaced by client. Cut-in reset to 8.5 bar.',
                    root='System leak, not the pump')
        # Tapi: warranty claim resolved, seal replaced
        tp = self.jobs['tapi']
        self.ticket(tp.asset_ids[3], 'warranty', 'high', 95 * 24, 'Seal leaking on coolant pump 4.', engineer='mitesh', state='closed',
                    resolution='Mechanical seal replaced under warranty. Coolant had metal fines; filter advised.', root='Abrasive coolant')
        # Vapi: commissioning support waiting for the site
        self.ticket(v.asset_ids[0], 'commissioning', 'normal', 40, 'Commissioning of 3 mud pumps once foundation is cured.',
                    engineer='sagar', state='assigned')

        self.env['mp.amc']._cron_service()

        # close activities the scenario has already moved past
        for job in self.jobs.values():
            if job.stage != 'order':
                job.activity_ids.unlink()
        _logger.info('Pump Works demo: %d works orders, Sanand AMC %s', len(self.jobs), s_amc.name)


SUPPLY_DELAY = {'rajkot': 30, 'vatva': 14, 'poly': 12, 'gear': 10, 'steel': 4, 'seal': 18, 'motors': 12, 'engines': 30,
                'fab': 7, 'panels': 18, 'flow': 18, 'brass': 6}


# ---------------------------------------------------------------- unload
def unload(env):
    env = env(su=True)
    Rec = env['mp.demo.record']
    rows = Rec.search([])
    tracked = {}
    for r in rows:
        tracked.setdefault(r.res_model, []).append(r.res_id)

    def recs(model):
        return env[model].with_context(active_test=False).browse(tracked.get(model, [])).exists()

    partners = recs('res.partner')
    commercial = partners | partners.mapped('child_ids')
    jobs = recs('mp.job') | env['mp.job'].search([('partner_id', 'in', commercial.ids)])
    sales = recs('sale.order') | env['sale.order'].search([('partner_id', 'in', commercial.ids)]) | jobs.mapped('sale_id')
    pos = recs('purchase.order') | env['purchase.order'].search([('partner_id', 'in', commercial.ids)]) | jobs.mapped('purchase_ids')
    mos = recs('mrp.production') | jobs.mapped('production_ids')

    # service
    tickets = recs('mp.ticket') | env['mp.ticket'].search([('partner_id', 'in', commercial.ids)])
    amcs = recs('mp.amc') | env['mp.amc'].search([('partner_id', 'in', commercial.ids)])
    assets = recs('mp.asset') | env['mp.asset'].with_context(active_test=False).search([('partner_id', 'in', commercial.ids)])
    leads = recs('crm.lead') | env['crm.lead'].with_context(active_test=False).search([('partner_id', 'in', commercial.ids)])
    leads.write({'mp_asset_id': False, 'mp_amc_id': False})
    tickets.unlink()
    assets.write({'amc_id': False})
    amcs.unlink()
    jobs.mapped('unit_ids').write({'asset_id': False}) if jobs else None
    assets.unlink()

    # stock: reverse every done move line, then delete moves and pickings
    pickings = recs('stock.picking') | sales.mapped('picking_ids') | pos.mapped('picking_ids')
    moves = recs('stock.move') | pickings.mapped('move_ids') | mos.mapped('move_raw_ids') | mos.mapped('move_finished_ids')
    Quant = env['stock.quant']
    for ml in moves.mapped('move_line_ids').filtered(lambda l: l.state == 'done'):
        if ml.product_id.is_storable:
            qty = ml.quantity_product_uom
            if ml.location_dest_id.usage == 'internal':
                Quant._update_available_quantity(ml.product_id, ml.location_dest_id, -qty, lot_id=ml.lot_id, package_id=ml.result_package_id)
            if ml.location_id.usage == 'internal':
                Quant._update_available_quantity(ml.product_id, ml.location_id, qty, lot_id=ml.lot_id, package_id=ml.package_id)
    env.flush_all()
    products = moves.mapped('product_id')
    if moves:
        env.cr.execute('DELETE FROM stock_move_line WHERE move_id IN %s', (tuple(moves.ids),))
        env.cr.execute('UPDATE mp_job_material SET purchase_line_id = NULL WHERE job_id IN %s', (tuple(jobs.ids or [0]),))
        env.cr.execute('DELETE FROM stock_move WHERE id IN %s', (tuple(moves.ids),))
    if mos:
        env.cr.execute('DELETE FROM mrp_production WHERE id IN %s', (tuple(mos.ids),))
    if pickings:
        env.cr.execute('DELETE FROM stock_move_line WHERE picking_id IN %s', (tuple(pickings.ids),))
        env.cr.execute('DELETE FROM stock_picking WHERE id IN %s', (tuple(pickings.ids),))
    env.invalidate_all()
    zero = Quant.search([('product_id', 'in', products.ids)]).filtered(lambda q: abs(q.quantity) < 1e-6 and abs(q.reserved_quantity) < 1e-6)
    zero.sudo().unlink()

    # money: payments, then invoices and bills
    payments = recs('account.payment') | env['account.payment'].search([('partner_id', 'in', commercial.ids)])
    payments.move_id.line_ids.remove_move_reconcile()
    for p in payments:
        if p.state != 'draft':
            p.action_draft()
    payments.unlink()
    moves_acc = recs('account.move') | env['account.move'].search([('partner_id', 'in', commercial.ids)])
    moves_acc = moves_acc.exists()
    moves_acc.line_ids.remove_move_reconcile()
    for m in moves_acc.filtered(lambda m: m.state == 'posted'):
        m.button_draft()
    moves_acc.with_context(force_delete=True).unlink()

    # purchase
    for po in pos:
        po.locked = False
        if po.state != 'cancel':
            po.button_cancel()
    pos.unlink()

    # activities and works orders
    env['mail.activity'].search([('res_model', '=', 'mp.job'), ('res_id', 'in', jobs.ids)]).unlink()
    jobs.unlink()

    # sales
    for so in sales:
        if so.state != 'cancel':
            so._action_cancel()
    sales.unlink()
    leads.unlink()
    recs('product.supplierinfo').unlink()

    # partners: contacts first, then companies
    for p in sorted(commercial.exists(), key=lambda p: 0 if p.parent_id else 1):
        try:
            with env.cr.savepoint():
                p.unlink()
        except Exception:  # noqa: BLE001
            p.active = False
    rows.unlink()
    _logger.info('Pump Works demo removed')
    return True
