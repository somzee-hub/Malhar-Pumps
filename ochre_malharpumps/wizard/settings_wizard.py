from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.common import DEFAULTS, is_director, param, set_param

LABELS = {
    'margin_floor': 'Margin floor on quotations (%)',
    'advance_pct': 'Advance with order, domestic (%)',
    'export_advance_pct': 'Advance with order, export (%)',
    'commissioning_pct': 'Held until commissioning (%)',
    'drawing_days': 'Customer turnaround on drawings (days)',
    'service_factor': 'Motor margin over shaft power (factor)',
    'flow_tol': 'Flow tolerance on test (%)',
    'head_tol': 'Head tolerance on test (%)',
    'eff_tol': 'Efficiency allowed below catalogue (points)',
    'hydro_factor': 'Hydro test pressure (x shut-off pressure)',
    'hydro_minutes': 'Hydro test hold time (minutes)',
    'fire_150_head_pct': 'Fire pump head at 150% flow, at least (% of rated)',
    'fire_shutoff_pct': 'Fire pump shut-off head, at most (% of rated)',
    'meter_error_pct': 'Flowmeter accuracy limit (%)',
    'water_meter_error_pct': 'Water meter accuracy limit (%)',
    'warranty_months_dispatch': 'Warranty from dispatch (months)',
    'warranty_months_commissioning': 'Warranty from commissioning (months)',
    'sla_critical': 'SLA critical (hours)',
    'sla_high': 'SLA high (hours)',
    'sla_normal': 'SLA normal (hours)',
    'preventive_days': 'Open preventive ticket before due (days)',
    'amc_renewal_days': 'Open AMC renewal before end (days)',
    'erosion_points': 'Warn when margin falls below quoted by (points)',
    'test_cost': 'Test bed cost per attempt (at most 3% of the price)',
    'late_vendor_days': 'Extra vendor delay in forecasts (days)',
    'dead_days': 'Dead stock after no issue for (days)',
    'mcp_write': 'AI assistants may create and update records (1 yes, 0 no)',
    'po_head_limit': 'PO needs Purchase Head above',
    'po_director_limit': 'PO needs a Director above',
}


class SettingsWizard(models.TransientModel):
    _name = 'mp.settings.wizard'
    _description = 'Malhar Pumps settings'

    for _k in DEFAULTS:
        locals()[_k] = fields.Float(LABELS.get(_k, _k), digits=(12, 2))
    del _k

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        for k in DEFAULTS:
            if k in fields_list:
                res[k] = param(self.env, k)
        return res

    def action_save(self):
        if not is_director(self.env):
            raise UserError(self.env._('Only a Director can change settings.'))
        for k in DEFAULTS:
            val = self[k]
            set_param(self.env, k, int(val) if float(val).is_integer() else val)
        company = self.env.company.sudo()
        company.write({'po_double_validation': 'two_step', 'po_double_validation_amount': self.po_head_limit})
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.env._('Settings saved'), 'type': 'success', 'message': self.env._('New values apply from now.'),
                           'next': {'type': 'ir.actions.act_window_close'}}}
