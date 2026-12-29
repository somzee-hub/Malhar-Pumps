{
    'name': 'Malhar Pumps: Manufacturing, Projects and Purchase',
    'version': '20.0.3.0.0',
    'summary': 'Pump order stages, project-wise purchase, job cards and machine time inside standard Manufacturing, Project, Sales and Purchase',
    'description': """
Extends the standard Manufacturing app
======================================
Confirming a pump quotation opens the project, the manufacturing orders and the job cards.
Purchases, machine time and cost are read project by project.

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
        'project', 'sale_project', 'project_mrp', 'project_purchase', 'sale_mrp', 'maintenance',
    ],
    'data': [
        'security/security.xml',
        'security/ir.access.csv',
        'data/sequences.xml',
        'data/ir_config_parameter.xml',
        'data/cron.xml',
        'data/project_stages.xml',
        'report/report_actions.xml',
        'wizard/wizard_views.xml',
        'views/pump_model_views.xml',
        'views/crm_lead_views.xml',
        'views/sale_order_views.xml',
        'views/job_views.xml',
        'views/service_views.xml',
        'views/config_views.xml',
        'views/link_views.xml',
        'views/smart_views.xml',
        'views/menus.xml',
        'report/report_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'ochre_malharpumps/static/src/cockpit/*.js',
            'ochre_malharpumps/static/src/cockpit/*.xml',
            'ochre_malharpumps/static/src/cockpit/*.scss',
            'ochre_malharpumps/static/src/scss/stagebar.scss',
            'ochre_malharpumps/static/src/smart/*',
        ],
    },
    'images': ['static/description/icon.png', 'static/src/img/ochre-logo.png'],
    'post_init_hook': 'post_init_hook',
    'application': False,
    'installable': True,
}
