from odoo import fields, models
from odoo.exceptions import UserError

from ..models.common import is_director


class OverrideWizard(models.TransientModel):
    _name = 'mp.override.wizard'
    _description = 'Director override of a gate'

    job_id = fields.Many2one('mp.job', required=True)
    issues = fields.Text('Open points', readonly=True)
    reason = fields.Text('Reason', required=True)

    def action_confirm(self):
        if not is_director(self.env):
            raise UserError(self.env._('Only a Director can override a gate.'))
        if not self.reason or len(self.reason.strip()) < 10:
            raise UserError(self.env._('Write the reason in a full sentence; it stays on the record.'))
        self.job_id._override_move(self.reason.strip())
        return {'type': 'ir.actions.act_window_close'}
