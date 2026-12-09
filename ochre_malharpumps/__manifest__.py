{
    'name': 'Pump Works by Ochre (Malhar Pumps demo)',
    'version': '20.0.1.0.0',
    'summary': 'Pump and flowmeter manufacturing: enquiry and pump selection to performance test, dispatch, commissioning, warranty and AMC',
    'description': """
Pump Works by Ochre
===================
One works order carries every pump order from enquiry to service: duty point and pump
selection on the enquiry, techno-commercial offer with a margin floor, advance, datasheet
and GA drawing approval, long-lead castings, motors and seals, manufacturing orders,
performance and hydro testing against ISO 9906 tolerances (NFPA 20 points for fire pumps),
third-party inspection, dispatch against payment, installation and commissioning,
installed pump register with warranty, service tickets with SLA and AMC.

Built for GEN Creative Engineers Limited (Malhar Pumps), Ahmedabad. Reusable for any pump,
valve, flowmeter or rotating equipment manufacturer in India.
""",
    'category': 'Manufacturing',
    'author': 'Ochre Tech and Marketing Pvt Ltd',
    'website': 'https://ochre.digital',
    'license': 'OPL-1',
    'depends': [
        'crm', 'sale_management', 'sale_crm', 'sale_margin', 'sale_stock',
        'purchase', 'purchase_stock', 'stock', 'mrp', 'account', 'hr', 'mail',
    ],
    'data': [
        'security/security.xml',
        'security/ir.access.csv',
        'data/sequences.xml',
        'data/ir_config_parameter.xml',
        'data/cron.xml',
        'report/report_actions.xml',
        'wizard/wizard_views.xml',
        'views/pump_model_views.xml',
        'views/crm_lead_views.xml',
        'views/sale_order_views.xml',
        'views/job_views.xml',
        'views/service_views.xml',
        'views/config_views.xml',
        'views/menus.xml',
        'report/report_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'ochre_malharpumps/static/src/cockpit/*.js',
            'ochre_malharpumps/static/src/cockpit/*.xml',
            'ochre_malharpumps/static/src/cockpit/*.scss',
        ],
    },
    'images': ['static/description/icon.png', 'static/src/img/ochre-logo.png'],
    'post_init_hook': 'post_init_hook',
    'application': True,
    'installable': True,
}
