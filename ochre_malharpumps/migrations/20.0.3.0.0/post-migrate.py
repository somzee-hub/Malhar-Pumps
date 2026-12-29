from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Machines, job work rates and stage history for records already there. Nothing is deleted."""
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    from odoo.addons.ochre_malharpumps import hooks
    hooks._setup_masters(env)
    env['mp.job'].search([])._start_log()
