from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.common import need


class ReceiptWizard(models.TransientModel):
    _name = 'mp.receipt.wizard'
    _description = 'Record a customer receipt against a payment milestone'

    job_id = fields.Many2one('mp.job', required=True)
    milestone_id = fields.Many2one('mp.job.milestone', required=True, domain="[('job_id', '=', job_id), ('state', '!=', 'received')]")
    currency_id = fields.Many2one(related='job_id.currency_id')
    amount = fields.Monetary(required=True)
    date = fields.Date(default=fields.Date.context_today, required=True)
    reference = fields.Char('UTR or cheque number')

    @api.onchange('milestone_id')
    def _onchange_milestone(self):
        if self.milestone_id:
            self.amount = self.milestone_id.balance

    def action_confirm(self):
        need(self.env, 'ochre_malharpumps.group_acc_exec', 'record a customer receipt')
        if self.amount <= 0:
            raise UserError(self.env._('Enter the amount received.'))
        self.job_id._record_receipt(self.milestone_id, self.amount, self.date, self.reference)
        return {'type': 'ir.actions.act_window_close'}
