from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import motor_size, param


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    mp_application = fields.Selection([
        ('process', 'Process transfer'), ('dairy', 'Dairy and food'), ('chemical', 'Chemical and acid'),
        ('effluent', 'Effluent and slurry'), ('fire', 'Fire fighting'), ('water', 'Water supply'),
        ('coolant', 'Machine coolant'), ('metering', 'Flow measurement'), ('drum', 'Drum transfer'),
    ], string='Application')
    mp_liquid = fields.Char('Liquid handled')
    mp_flow = fields.Float('Flow (m3/h)')
    mp_head = fields.Float('Total head (m)')
    mp_temp = fields.Float('Temperature (C)', default=30.0)
    mp_sg = fields.Float('Specific gravity', default=1.0)
    mp_viscosity = fields.Float('Viscosity (cP)', default=1.0)
    mp_moc = fields.Char('MOC asked for')
    mp_qty = fields.Integer('Quantity', default=1)
    mp_model_id = fields.Many2one('mp.pump.model', string='Selected model')
    mp_install = fields.Boolean('Installation in our scope')
    mp_export = fields.Boolean('Export enquiry')
    mp_tpi = fields.Boolean('Third-party inspection')
    mp_hyd_kw = fields.Float('Hydraulic power (kW)', compute='_compute_mp_power', digits=(12, 2))
    mp_shaft_kw = fields.Float('Shaft power (kW)', compute='_compute_mp_power', digits=(12, 2))
    mp_motor_kw = fields.Float('Suggested motor (kW)', compute='_compute_mp_power', digits=(12, 2))
    mp_estimate = fields.Monetary('Quick estimate', compute='_compute_mp_power', currency_field='company_currency')
    mp_fit_note = fields.Char('Selection note', compute='_compute_mp_power')
    mp_asset_id = fields.Many2one('mp.asset', string='Installed pump')
    mp_amc_id = fields.Many2one('mp.amc', string='AMC to renew')

    @api.depends('mp_flow', 'mp_head', 'mp_sg', 'mp_model_id', 'mp_qty', 'mp_viscosity')
    def _compute_mp_power(self):
        factor = param(self.env, 'service_factor')
        for lead in self:
            model = lead.mp_model_id
            hyd = (lead.mp_sg or 1.0) * 9.81 * (lead.mp_flow or 0.0) * (lead.mp_head or 0.0) / 3600.0
            eff = (model.efficiency or 60.0) / 100.0 if model and not model.is_meter else 0.6
            shaft = hyd / eff if eff else 0.0
            lead.mp_hyd_kw = hyd
            lead.mp_shaft_kw = shaft
            lead.mp_motor_kw = motor_size(shaft * factor) if shaft else 0.0
            lead.mp_estimate = (model.list_price or 0.0) * (lead.mp_qty or 1) if model else 0.0
            note = ''
            if model and not model.is_meter and (lead.mp_flow or lead.mp_head):
                if not (model.flow_min <= lead.mp_flow <= model.flow_max) or not (model.head_min <= lead.mp_head <= model.head_max):
                    note = 'Duty point outside the %s range' % model.code
                elif model.motor_kw and lead.mp_motor_kw > model.motor_kw:
                    note = 'Needs a %.1f kW motor, larger than the standard %.1f kW' % (lead.mp_motor_kw, model.motor_kw)
                else:
                    note = 'Duty point inside the %s range' % model.code
            if lead.mp_viscosity and lead.mp_viscosity > 20:
                note = (note + '; ' if note else '') + 'viscous liquid, apply correction'
            lead.mp_fit_note = note

    def _mp_candidates(self):
        self.ensure_one()
        dom = [('is_meter', '=', False), ('flow_min', '<=', self.mp_flow), ('flow_max', '>=', self.mp_flow),
               ('head_min', '<=', self.mp_head), ('head_max', '>=', self.mp_head)]
        if self.mp_application == 'fire':
            dom.append(('category', '=', 'fire'))
        return self.env['mp.pump.model'].search(dom, order='efficiency desc')

    def action_mp_select_model(self):
        for lead in self:
            if not lead.mp_flow or not lead.mp_head:
                raise UserError(self.env._('Enter the duty point (flow and head) first.'))
            found = lead._mp_candidates()
            if not found:
                raise UserError(self.env._('No standard model covers %(f)s m3/h at %(h)s m. Treat it as a custom-built pump.',
                                           f=lead.mp_flow, h=lead.mp_head))
            lead.mp_model_id = found[0]
            lead.message_post(body=self.env._('Pump selected: %(m)s (best efficiency of %(n)s models that cover the duty point).',
                                              m=found[0].display_name, n=len(found)))
        return True

    def action_mp_quotation(self):
        self.ensure_one()
        if not self.mp_model_id:
            raise UserError(self.env._('Select a pump model first.'))
        partner = self.partner_id or self.env['res.partner'].create({'name': self.partner_name or self.contact_name or self.name})
        if not self.partner_id:
            self.partner_id = partner
        order = self.env['sale.order'].create({
            'partner_id': partner.id,
            'opportunity_id': self.id,
            'user_id': self.user_id.id or self.env.user.id,
            'team_id': self.team_id.id,
            'mp_install': self.mp_install,
            'mp_export': self.mp_export,
            'mp_tpi': self.mp_tpi,
            'order_line': [(0, 0, {'product_id': self.mp_model_id.product_id.id, 'product_uom_qty': self.mp_qty or 1})],
        })
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': order.id, 'view_mode': 'form'}
