from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Existing works orders get their project, manufacturing orders and job card routing. Nothing is deleted."""
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    from odoo.addons.ochre_malharpumps import hooks
    hooks._setup_features(env)
    hooks._setup_masters(env)
    jobs = env['mp.job'].search([])
    for job in jobs:
        for mo in job.production_ids:
            job.unit_ids.filtered(lambda u: u.model_id.product_id == mo.product_id and not u.mp_production_id).write({'mp_production_id': mo.id})
    jobs._link_project()
    jobs.filtered(lambda j: j.stage in ('order', 'design', 'material'))._create_productions()
