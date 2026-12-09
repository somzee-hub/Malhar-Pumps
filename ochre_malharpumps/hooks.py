import logging

from odoo.tools import config

_logger = logging.getLogger(__name__)

PASSWORD = '1234'

COMPANY = {
    'name': 'GEN Creative Engineers Limited',
    'street': 'Plot 0000, GIDC Estate Phase III',
    'street2': 'Vatva',
    'city': 'Ahmedabad',
    'zip': '382445',
    'email': 'info@example.com',
    'phone': '+91 00000 00000',
    'website': False,
}

DEPARTMENTS = ['Management', 'Sales', 'Engineering', 'Purchase and Stores', 'Production', 'Quality', 'Accounts', 'Service', 'HR and Admin']

# login, name, role, department, job title, manager login
USERS = [
    ('gaurang', 'Gaurang Shah', 'director', 'Management', 'Managing Director', False),
    ('anu', 'Anu Patel', 'director', 'Management', 'Director', False),
    ('hitesh', 'Hitesh Desai', 'sales_head', 'Sales', 'Sales Head', 'gaurang'),
    ('kunal', 'Kunal Mehta', 'sales_exec', 'Sales', 'Sales Executive', 'hitesh'),
    ('riya', 'Riya Parikh', 'sales_exec', 'Sales', 'Sales Executive', 'hitesh'),
    ('nirav', 'Nirav Joshi', 'sales_exec', 'Sales', 'Export Executive', 'hitesh'),
    ('bhavin', 'Bhavin Trivedi', 'eng_head', 'Engineering', 'Engineering Head', 'gaurang'),
    ('jigar', 'Jigar Panchal', 'eng_exec', 'Engineering', 'Design Engineer', 'bhavin'),
    ('mehul', 'Mehul Thakkar', 'purchase_head', 'Purchase and Stores', 'Purchase Head', 'anu'),
    ('dharmesh', 'Dharmesh Rathod', 'purchase_exec', 'Purchase and Stores', 'Stores and Dispatch Executive', 'mehul'),
    ('ramesh', 'Ramesh Prajapati', 'prod_head', 'Production', 'Production Head', 'gaurang'),
    ('vipul', 'Vipul Chauhan', 'prod_exec', 'Production', 'Production Supervisor', 'ramesh'),
    ('ketan', 'Ketan Vyas', 'qc_head', 'Quality', 'Quality Head', 'gaurang'),
    ('hardik', 'Hardik Solanki', 'qc_exec', 'Quality', 'QC Inspector', 'ketan'),
    ('paresh', 'Paresh Modi', 'acc_head', 'Accounts', 'Accounts Head', 'anu'),
    ('hetal', 'Hetal Shah', 'acc_exec', 'Accounts', 'Accounts Executive', 'paresh'),
    ('chirag', 'Chirag Patel', 'service_head', 'Service', 'Service Head', 'gaurang'),
    ('mitesh', 'Mitesh Barot', 'service_exec', 'Service', 'Service Engineer', 'chirag'),
    ('sagar', 'Sagar Dave', 'service_exec', 'Service', 'Service Engineer', 'chirag'),
    ('falguni', 'Falguni Bhatt', 'hr', 'HR and Admin', 'HR and Admin Executive', 'anu'),
    ('tejas', 'Tejas Pandya', 'support', 'HR and Admin', 'IT Support', 'anu'),
]

# employees only, no login
CREW = [
    ('Bharat Vaghela', 'Machinist', 'Production'),
    ('Jayesh Makwana', 'Fitter', 'Production'),
    ('Rakesh Thakor', 'Welder', 'Production'),
    ('Sanjay Parmar', 'Test Bed Operator', 'Quality'),
    ('Manish Rabari', 'Painter', 'Production'),
    ('Ashok Dabhi', 'Service Technician', 'Service'),
]

# code, name, cost, long lead, from stock
COMPONENTS = [
    ('C-SS-CAS25', 'SS316 casing casting 25 mm', 4200, True, False),
    ('C-SS-IMP25', 'SS316 impeller casting 25 mm', 1900, True, False),
    ('C-SS-CAS50', 'SS316 casing casting 50 mm', 9800, True, False),
    ('C-SS-IMP50', 'SS316 impeller casting 50 mm', 4100, True, False),
    ('C-SS-STG', 'SS304 multistage bowl and impeller set', 38000, True, False),
    ('C-CI-CAS100', 'CI casing casting 100 mm, fire pump', 21000, True, False),
    ('C-BR-IMP100', 'Bronze impeller 100 mm, fire pump', 14500, True, False),
    ('C-CI-CAS80', 'CI casing casting 80 mm, mud pump', 12500, True, False),
    ('C-CI-IMP80', 'CI open impeller 80 mm', 5200, True, False),
    ('C-PP-CAS40', 'Polypropylene casing moulding 40 mm', 3400, True, False),
    ('C-PP-IMP40', 'Polypropylene impeller 40 mm', 1600, True, False),
    ('C-GEAR25', 'Hardened gear set 25 mm', 6500, False, False),
    ('C-SHAFT', 'SS410 shaft, machined', 1800, False, True),
    ('C-SEAL-SIC', 'Mechanical seal SiC/SiC', 5600, True, False),
    ('C-SEAL-CAR', 'Mechanical seal carbon/ceramic', 1450, False, False),
    ('C-BRG', 'Bearing set', 850, False, True),
    ('C-MOT-2.2', 'Motor 2.2 kW 2 pole TEFC', 11500, True, False),
    ('C-MOT-3.7', 'Motor 3.7 kW 2 pole TEFC', 16200, True, False),
    ('C-MOT-5.5', 'Motor 5.5 kW 2 pole TEFC', 21000, True, False),
    ('C-MOT-5.5FLP', 'Flameproof motor 5.5 kW Ex d IIB', 46000, True, False),
    ('C-MOT-7.5', 'Motor 7.5 kW 2 pole TEFC', 26500, True, False),
    ('C-MOT-15', 'Motor 15 kW 4 pole TEFC', 52000, True, False),
    ('C-MOT-22', 'Motor 22 kW 2 pole TEFC', 78000, True, False),
    ('C-MOT-55', 'Motor 55 kW 2 pole TEFC', 205000, True, False),
    ('C-DSL-75', 'Diesel engine 75 HP with radiator and batteries', 485000, True, False),
    ('C-BASE', 'Base frame, fabricated', 3200, False, False),
    ('C-SKID', 'Fire pump skid frame with headers', 145000, True, False),
    ('C-PANEL-FF', 'Fire pump auto control panel', 85000, True, False),
    ('C-AIRMOT', 'Air motor for drum pump', 9500, False, False),
    ('C-TUBE-BDP', 'SS316 drum pump tube 1 m', 2600, False, True),
    ('C-EMF-TUBE', 'Flowmeter sensor tube 80 mm, PTFE lined', 21000, True, False),
    ('C-EMF-TX', 'Flowmeter transmitter with display', 14500, True, False),
    ('C-WM-BODY', 'Brass water meter body 15 mm with register', 620, False, True),
    ('C-FAST', 'Fasteners and gasket kit', 300, False, True),
]

_STD = ['C-SHAFT', 'C-BRG', 'C-BASE', 'C-FAST']
# code, name, category, price, flow min/max, head min/max, eff, motor kW, moc, seal, drive, lead days, bom
MODELS = [
    ('CF-25', 'CF Series SS centrifugal pump 25 mm', 'ss_centrifugal', 46500, 1, 12, 10, 36, 52, 2.2, 'AISI 316', 'SiC/SiC', 'motor', 21,
     ['C-SS-CAS25', 'C-SS-IMP25', 'C-SEAL-SIC', 'C-MOT-2.2'] + _STD),
    ('CF-50', 'CF Series SS centrifugal pump 50 mm', 'ss_centrifugal', 84000, 6, 40, 15, 50, 62, 7.5, 'AISI 316', 'SiC/SiC', 'motor', 25,
     ['C-SS-CAS50', 'C-SS-IMP50', 'C-SEAL-SIC', 'C-MOT-7.5'] + _STD),
    ('MC-4', 'MC vertical multistage pump 4 inch', 'multistage', 198000, 5, 25, 60, 200, 60, 22, 'AISI 304', 'Cartridge SiC/SiC', 'motor', 35,
     ['C-SS-STG', 'C-SEAL-SIC', 'C-MOT-22'] + _STD),
    ('PP-40', 'Horizontal polypropylene chemical pump 40 mm', 'chemical', 44000, 2, 20, 10, 30, 48, 3.7, 'Polypropylene', 'Carbon/ceramic', 'motor', 21,
     ['C-PP-CAS40', 'C-PP-IMP40', 'C-SEAL-CAR', 'C-MOT-3.7'] + _STD),
    ('FP-50', 'Flameproof SS chemical transfer pump 50 mm', 'flameproof', 112000, 5, 30, 15, 45, 58, 5.5, 'AISI 316', 'SiC/SiC', 'motor', 30,
     ['C-SS-CAS50', 'C-SS-IMP50', 'C-SEAL-SIC', 'C-MOT-5.5FLP'] + _STD),
    ('FFE-100', 'Main fire pump, motor driven, 100 mm', 'fire', 385000, 110, 180, 60, 90, 72, 55, 'CI casing, bronze impeller', 'Carbon/ceramic', 'motor', 40,
     ['C-CI-CAS100', 'C-BR-IMP100', 'C-SEAL-CAR', 'C-MOT-55'] + _STD),
    ('FFD-100', 'Diesel fire pump set on skid with auto panel', 'fire', 1140000, 110, 180, 60, 90, 72, 0, 'CI casing, bronze impeller', 'Carbon/ceramic', 'diesel', 45,
     ['C-CI-CAS100', 'C-BR-IMP100', 'C-SEAL-CAR', 'C-DSL-75', 'C-SKID', 'C-PANEL-FF'] + _STD),
    ('FJ-25', 'Jockey pump, vertical multistage', 'jockey', 62000, 3, 10, 70, 95, 50, 5.5, 'AISI 304', 'Carbon/ceramic', 'motor', 25,
     ['C-SS-CAS25', 'C-SS-IMP25', 'C-SEAL-CAR', 'C-MOT-5.5'] + _STD),
    ('MSP-80', 'MSP self priming mud pump 80 mm', 'mud', 118000, 20, 120, 10, 40, 55, 15, 'Cast iron', 'Carbon/ceramic', 'motor', 28,
     ['C-CI-CAS80', 'C-CI-IMP80', 'C-SEAL-CAR', 'C-MOT-15'] + _STD),
    ('GP-25', 'Rotary external gear pump 25 mm', 'gear', 41000, 1, 6, 20, 80, 55, 2.2, 'Cast iron, hardened gears', 'Carbon/ceramic', 'motor', 21,
     ['C-GEAR25', 'C-SEAL-CAR', 'C-MOT-2.2'] + _STD),
    ('BDP-1', 'Pneumatic barrel drum pump, SS316', 'barrel', 19500, 0.5, 3, 5, 15, 40, 0, 'AISI 316', 'PTFE', 'air', 14,
     ['C-AIRMOT', 'C-TUBE-BDP', 'C-FAST']),
    ('EMF-80', 'Electromagnetic flowmeter 80 mm', 'flowmeter', 56000, 0, 0, 0, 0, 0, 0, 'PTFE lined, SS316 electrodes', '', 'none', 21,
     ['C-EMF-TUBE', 'C-EMF-TX', 'C-FAST']),
    ('WM-15', 'Tap water meter 15 mm, brass', 'water_meter', 1150, 0, 0, 0, 0, 0, 0, 'Brass', '', 'none', 10,
     ['C-WM-BODY']),
]

CHECKS = [
    ('production', 'Castings inspected and machined to drawing', False),
    ('production', 'Impeller dynamically balanced', False),
    ('production', 'Shaft run-out within limit', False),
    ('production', 'Seal fitted and set', False),
    ('production', 'Motor or engine coupled and aligned', False),
    ('production', 'Direction of rotation checked', False),
    ('production', 'Painted, nameplate fixed with serial number', False),
    ('production', 'Fire pump nameplate shows rated flow, head and listing', True),
    ('commissioning', 'Foundation and grouting checked', False),
    ('commissioning', 'Suction and delivery piping supported, no strain on pump', False),
    ('commissioning', 'Alignment checked at site', False),
    ('commissioning', 'Earthing and motor protection checked', False),
    ('commissioning', 'Priming and rotation checked', False),
    ('commissioning', 'Run at duty point, readings recorded', False),
    ('commissioning', 'Operator training done', False),
    ('commissioning', 'Jockey cut-in and cut-out pressures set', True),
    ('commissioning', 'Diesel pump auto start on pressure drop tested', True),
]


def is_test_run():
    return bool(config.get('test_enable') or config.get('test_tags'))


def gstin_check(gst14):
    chars = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    total = 0
    for i, ch in enumerate(gst14):
        v = chars.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    return chars[(36 - total % 36) % 36]


def gstin(state_code, pan_body):
    """Placeholder GSTIN with a valid check digit. pan_body is 10 characters."""
    base = '%s%s1Z' % (state_code, pan_body)
    return base + gstin_check(base)


def _xmlid(env, record, name):
    data = env['ir.model.data'].sudo()
    if not data.search_count([('module', '=', 'ochre_malharpumps'), ('name', '=', name)]):
        data.create({'module': 'ochre_malharpumps', 'name': name, 'model': record._name, 'res_id': record.id, 'noupdate': True})


def _setup_company(env):
    company = env.ref('base.main_company')
    india = env.ref('base.in')
    vals = dict(COMPANY, country_id=india.id, state_id=env.ref('base.state_in_gj').id)
    company.write(vals)
    company.partner_id.write({'vat': gstin('24', 'AAAAA0000A')})
    company.write({'po_double_validation': 'two_step', 'po_double_validation_amount': 200000})
    try:
        env['res.lang']._activate_lang('en_IN')
    except Exception:  # noqa: BLE001
        _logger.info('English (India) not available')


def _setup_admin(env):
    admin = env.ref('base.user_admin')
    admin.write({'login': 'ochre', 'name': 'Ochre Admin', 'password': PASSWORD, 'email': 'ochre@example.com',
                 'notification_type': 'inbox'})


def _setup_users(env):
    """Create or refresh the demo users and their employees. Safe to run again."""
    Users = env['res.users'].sudo().with_context(no_reset_password=True, mail_create_nosubscribe=True)
    Dept = env['hr.department'].sudo()
    depts = {}
    for name in DEPARTMENTS:
        depts[name] = Dept.search([('name', '=', name)], limit=1) or Dept.create({'name': name})
    lang = 'en_IN' if env['res.lang'].search_count([('code', '=', 'en_IN'), ('active', '=', True)]) else 'en_US'
    users = {}
    for i, (login, name, role, dept, title, _mgr) in enumerate(USERS):
        if role == 'director':
            groups = [env.ref('ochre_malharpumps.group_director').id]
        elif role == 'hr':
            groups = [env.ref('base.group_user').id, env.ref('hr.group_hr_user').id]
        else:
            groups = [env.ref('ochre_malharpumps.group_%s' % role).id]
        vals = {'name': name, 'email': '%s@example.com' % login, 'notification_type': 'inbox', 'lang': lang,
                'phone': '+91 00000 %05d' % (101 + i)}
        user = Users.with_context(active_test=False).search([('login', '=', login)], limit=1)
        if user:
            user.write(dict(vals, active=True))
        else:
            user = Users.create(dict(vals, login=login, password=PASSWORD, group_ids=[(6, 0, groups)]))
        users[login] = user
    Emp = env['hr.employee'].sudo()
    emps = {}
    for login, name, role, dept, title, _mgr in USERS:
        emp = Emp.search([('user_id', '=', users[login].id)], limit=1)
        vals = {'name': name, 'department_id': depts[dept].id, 'job_title': title,
                'work_email': '%s@example.com' % login, 'user_id': users[login].id}
        emps[login] = emp.write(vals) and emp if emp else Emp.create(vals)
    for login, name, role, dept, title, mgr in USERS:
        if mgr:
            emps[login].parent_id = emps[mgr]
    for i, (name, title, dept) in enumerate(CREW):
        if not Emp.search_count([('name', '=', name)]):
            Emp.create({'name': name, 'job_title': title, 'department_id': depts[dept].id,
                        'work_email': 'crew%02d@example.com' % (i + 1), 'parent_id': emps['ramesh' if dept != 'Service' else 'chirag'].id})
    for dept, login in (('Management', 'gaurang'), ('Sales', 'hitesh'), ('Engineering', 'bhavin'), ('Purchase and Stores', 'mehul'),
                        ('Production', 'ramesh'), ('Quality', 'ketan'), ('Accounts', 'paresh'), ('Service', 'chirag'), ('HR and Admin', 'anu')):
        depts[dept].manager_id = emps[login]
    team = env.ref('sales_team.team_sales_department', raise_if_not_found=False)
    if team:
        team.sudo().write({'name': 'Pump Sales', 'user_id': users['hitesh'].id})
        team.sudo().member_ids = [(4, users[l].id) for l in ('hitesh', 'kunal', 'riya', 'nirav')]
    return users


def _setup_masters(env):
    Product = env['product.product'].sudo()
    Bom = env['mrp.bom'].sudo()
    Model = env['mp.pump.model'].sudo()
    cat = env['product.category'].sudo()
    pc_comp = cat.search([('name', '=', 'Pump components')], limit=1) or cat.create({'name': 'Pump components'})
    pc_fin = cat.search([('name', '=', 'Pumps and meters')], limit=1) or cat.create({'name': 'Pumps and meters'})
    comps = {}
    for code, name, cost, ll, stock in COMPONENTS:
        p = Product.with_context(active_test=False).search([('default_code', '=', code)], limit=1)
        if not p:
            p = Product.create({'name': name, 'default_code': code, 'type': 'consu', 'is_storable': True,
                                'standard_price': cost, 'list_price': round(cost * 1.4), 'sale_ok': False,
                                'purchase_ok': True, 'categ_id': pc_comp.id, 'mp_long_lead': ll, 'mp_from_stock': stock})
        comps[code] = p
    for (code, name, categ, price, fmin, fmax, hmin, hmax, eff, kw, moc, seal, drive, lead, bom) in MODELS:
        p = Product.with_context(active_test=False).search([('default_code', '=', code)], limit=1)
        cost = round(sum(comps[c].standard_price for c in bom) * 1.15)
        if not p:
            p = Product.create({'name': name, 'default_code': code, 'type': 'consu', 'is_storable': True,
                                'list_price': price, 'standard_price': cost, 'sale_ok': True, 'purchase_ok': False,
                                'categ_id': pc_fin.id, 'invoice_policy': 'order'})
            _xmlid(env, p, 'product_%s' % code.lower().replace('-', '_'))
        if not Bom.search_count([('product_tmpl_id', '=', p.product_tmpl_id.id)]):
            Bom.create({'product_tmpl_id': p.product_tmpl_id.id, 'product_qty': 1, 'type': 'normal',
                        'bom_line_ids': [(0, 0, {'product_id': comps[c].id, 'product_qty': 4 if (code == 'FJ-25' and c == 'C-SS-IMP25') else 1})
                                         for c in bom]})
        if not Model.with_context(active_test=False).search_count([('code', '=', code)]):
            Model.create({'code': code, 'name': name, 'category': categ, 'product_id': p.id, 'flow_min': fmin, 'flow_max': fmax,
                          'head_min': hmin, 'head_max': hmax, 'efficiency': eff, 'motor_kw': kw, 'moc': moc, 'seal': seal,
                          'drive': drive, 'lead_days': lead})
    for code, name, price in (('S-SPARES', 'Spares kit (seal, bearings, gaskets)', 8500), ('S-AMC', 'Annual maintenance contract, per pump', 9500),
                              ('S-COMM', 'Installation and commissioning visit', 18000)):
        p = Product.with_context(active_test=False).search([('default_code', '=', code)], limit=1)
        if not p:
            p = Product.create({'name': name, 'default_code': code, 'type': 'service' if code != 'S-SPARES' else 'consu',
                                'list_price': price, 'standard_price': round(price * 0.55), 'sale_ok': True, 'purchase_ok': False,
                                'invoice_policy': 'order'})
        _xmlid(env, p, {'S-SPARES': 'product_spares_kit', 'S-AMC': 'product_amc', 'S-COMM': 'product_commissioning'}[code])
    Tmpl = env['mp.checklist.template'].sudo()
    if not Tmpl.search_count([]):
        Tmpl.create([{'kind': k, 'name': n, 'fire_only': f, 'sequence': (i + 1) * 10} for i, (k, n, f) in enumerate(CHECKS)])
    _set_taxes(env)


def _gst18(env):
    """18% GST group taxes from the Indian chart, activated. Empty if the chart is not loaded."""
    company = env.company
    out = []
    for xid in ('sgst_sale_18', 'sgst_purchase_18'):
        tax = env['account.tax']
        try:
            tax = env['account.chart.template'].with_company(company).ref(xid, raise_if_not_found=False) or tax
        except Exception:  # noqa: BLE001
            tax = env['account.tax']
        if tax:
            (tax | tax.children_tax_ids).sudo().write({'active': True})
        out.append(tax)
    return out


def _set_taxes(env):
    sale, purchase = _gst18(env)
    if not sale:
        _logger.warning('Pump Works: Indian 18%% GST not found, product taxes left as they are')
        return
    prods = env['product.template'].sudo().with_context(active_test=False).search([('default_code', '=like', 'C-%')]) \
        | env['mp.pump.model'].sudo().with_context(active_test=False).search([]).product_id.product_tmpl_id \
        | env['product.template'].sudo().search([('default_code', 'in', ('S-SPARES', 'S-AMC', 'S-COMM'))])
    prods.write({'taxes_id': [(6, 0, sale.ids)], 'supplier_taxes_id': [(6, 0, purchase.ids)] if purchase else []})


def _clear_mail(env):
    env['mail.mail'].sudo().search([('state', 'in', ('outgoing', 'exception'))]).unlink()


def post_init_hook(env):
    _setup_masters(env)
    if is_test_run():
        _logger.info('Pump Works: test run detected, company, admin and demo left standard')
        return
    if env.company.country_id.code != 'IN':
        _logger.warning('Pump Works: company country is not India, GST taxes may be missing')
    _setup_company(env)
    _setup_admin(env)
    users = _setup_users(env)
    _clear_mail(env)
    from . import demo_loader
    try:
        with env.cr.savepoint():
            demo_loader.load(env)
    except Exception:  # noqa: BLE001
        _logger.exception('Pump Works: demo data not loaded, use Configuration, Demo Data, Load')
    _clear_mail(env)
