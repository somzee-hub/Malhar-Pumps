from odoo.exceptions import UserError

PREFIX = 'ochre_malharpumps.'

DEFAULTS = {
    'margin_floor': 18.0,            # % on quotations
    'advance_pct': 30.0,             # domestic advance
    'export_advance_pct': 50.0,      # export advance
    'commissioning_pct': 10.0,       # held until commissioning when installation is in scope
    'drawing_days': 10,              # customer turnaround on drawings
    'service_factor': 1.15,          # motor margin over shaft power
    'flow_tol': 8.0,                 # ISO 9906 grade 2B flow tolerance %
    'head_tol': 5.0,                 # ISO 9906 grade 2B head tolerance %
    'eff_tol': 5.0,                  # efficiency points allowed below catalogue
    'hydro_factor': 1.5,             # hydro test pressure x shut-off pressure
    'hydro_minutes': 10,             # minimum hold time
    'fire_150_head_pct': 65.0,       # NFPA 20: head at 150% flow at least 65% of rated
    'fire_shutoff_pct': 140.0,       # NFPA 20: shut-off head at most 140% of rated
    'meter_error_pct': 0.5,          # electromagnetic flowmeter accuracy
    'water_meter_error_pct': 2.0,    # water meter accuracy, upper zone
    'warranty_months_dispatch': 18,
    'warranty_months_commissioning': 12,
    'sla_critical': 4,
    'sla_high': 24,
    'sla_normal': 72,
    'preventive_days': 15,
    'amc_renewal_days': 60,
    'erosion_points': 1.5,           # warn when expected margin falls this many points below the quoted margin
    'test_cost': 1200.0,             # test bed cost per pump, per attempt
    'late_vendor_days': 0.0,         # extra days added to every open purchase in the forecast
    'dead_days': 180,                # no issue for this many days: dead stock
    'mcp_write': 0,                  # 1: connected AI assistants may also create and update records
    'po_head_limit': 200000.0,      # PO above this needs Purchase Head (Odoo double validation)
    'po_director_limit': 1000000.0,  # PO above this needs a Director
}

MOTOR_SIZES = [0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3.7, 5.5, 7.5, 9.3, 11, 15, 18.5, 22, 30, 37,
               45, 55, 75, 90, 110, 132, 160]

STAGES = [
    ('order', 'Order Accepted'),
    ('design', 'Drawings'),
    ('material', 'Material Planning'),
    ('production', 'Production'),
    ('testing', 'Performance Testing'),
    ('released', 'QC'),
    ('dispatched', 'Dispatched'),
    ('commissioning', 'Installation'),
    ('closed', 'Closed'),
]
STAGE_KEYS = [s[0] for s in STAGES]
STAGE_NAMES = dict(STAGES)

# department group that moves a job OUT of each stage
STAGE_OWNER = {
    'order': ('ochre_malharpumps.group_sales_exec', 'Sales'),
    'design': ('ochre_malharpumps.group_eng_exec', 'Engineering'),
    'material': ('ochre_malharpumps.group_purchase_exec', 'Purchase and Stores'),
    'production': ('ochre_malharpumps.group_prod_exec', 'Production'),
    'testing': ('ochre_malharpumps.group_qc_exec', 'Quality'),
    'released': ('ochre_malharpumps.group_purchase_exec', 'Purchase and Stores (dispatch)'),
    'dispatched': ('ochre_malharpumps.group_service_exec', 'Service'),
    'commissioning': ('ochre_malharpumps.group_service_exec', 'Service'),
}

CATEGORIES = [
    ('ss_centrifugal', 'SS Centrifugal Pump'),
    ('multistage', 'Vertical Multistage Pump'),
    ('chemical', 'Chemical Pump'),
    ('flameproof', 'Flameproof Pump'),
    ('fire', 'Fire Fighting Pump'),
    ('jockey', 'Jockey Pump'),
    ('mud', 'Self Priming Mud Pump'),
    ('gear', 'Rotary Gear Pump'),
    ('barrel', 'Barrel Drum Pump'),
    ('submersible', 'Submersible Pump'),
    ('flowmeter', 'Electromagnetic Flowmeter'),
    ('water_meter', 'Water Meter'),
]
METER_CATEGORIES = ('flowmeter', 'water_meter')
FIRE_CATEGORIES = ('fire', 'jockey')


def param(env, key, cast=float):
    raw = env['ir.config_parameter'].sudo().get_str(PREFIX + key, '')
    default = DEFAULTS.get(key)
    if raw in ('', None, False):
        return default
    try:
        return cast(raw)
    except (TypeError, ValueError):
        return default


def set_param(env, key, value):
    env['ir.config_parameter'].sudo().set_str(PREFIX + key, str(value))


def has(env, xmlid):
    return env.user.has_group(xmlid)


def need(env, xmlid, what):
    if not env.su and not env.user.has_group(xmlid) and not env.user.has_group('ochre_malharpumps.group_director'):
        raise UserError(env._('You are not allowed to %s.', what))


def is_director(env):
    return env.su or env.user.has_group('ochre_malharpumps.group_director')


def inr(amount):
    """Indian grouping with the rupee sign: 12,34,567."""
    neg = amount < 0
    n = int(round(abs(amount)))
    s = str(n)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ','.join(parts + [tail])
    return ('-' if neg else '') + '₹' + s


def many(n, word):
    """1 day, 2 days"""
    return '%d %s%s' % (n, word, '' if n == 1 else 's')


def lakh(amount):
    if abs(amount) >= 1e7:
        return '₹%.2f Cr' % (amount / 1e7)
    if abs(amount) >= 1e5:
        return '₹%.1f L' % (amount / 1e5)
    return inr(amount)


def motor_size(kw):
    for size in MOTOR_SIZES:
        if size >= kw - 1e-9:
            return size
    return MOTOR_SIZES[-1]
