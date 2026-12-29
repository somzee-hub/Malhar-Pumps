from odoo import api, fields, models

from .common import CATEGORIES, FIRE_CATEGORIES, METER_CATEGORIES


class PumpModel(models.Model):
    _name = 'mp.pump.model'
    _description = 'Pump or meter model'
    _order = 'category, code'

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    category = fields.Selection(CATEGORIES, required=True)
    product_id = fields.Many2one('product.product', string='Product sold', required=True,
                                 help='Finished product, manufactured against its bill of materials.')
    flow_min = fields.Float('Flow from (m3/h)')
    flow_max = fields.Float('Flow up to (m3/h)')
    head_min = fields.Float('Head from (m)')
    head_max = fields.Float('Head up to (m)')
    efficiency = fields.Float('Catalogue efficiency (%)', help='Pump efficiency at best efficiency point.')
    moc = fields.Char('Material of construction')
    seal = fields.Char('Seal')
    motor_kw = fields.Float('Standard motor (kW)')
    drive = fields.Selection([('motor', 'Electric motor'), ('diesel', 'Diesel engine'),
                              ('air', 'Compressed air'), ('none', 'No drive')], default='motor')
    lead_days = fields.Integer('Manufacturing lead time (days)', default=21)
    is_fire = fields.Boolean(compute='_compute_kind', store=True)
    is_meter = fields.Boolean(compute='_compute_kind', store=True)
    list_price = fields.Float(related='product_id.lst_price', string='List price')
    cost = fields.Float(related='product_id.standard_price', string='Standard cost')
    active = fields.Boolean(default=True)

    _code_unique = models.Constraint('UNIQUE(code)', 'Model code must be unique.')

    @api.depends('category')
    def _compute_kind(self):
        for rec in self:
            rec.is_fire = rec.category in FIRE_CATEGORIES
            rec.is_meter = rec.category in METER_CATEGORIES

    @api.depends('code', 'name')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s %s' % (rec.code or '', rec.name or '')


class ChecklistTemplate(models.Model):
    _name = 'mp.checklist.template'
    _description = 'Checklist line template'
    _order = 'kind, sequence, id'

    name = fields.Char(required=True)
    kind = fields.Selection([('production', 'Production and assembly'), ('qc', 'Final QC before dispatch'),
                             ('commissioning', 'Installation and commissioning')], required=True)
    sequence = fields.Integer(default=10)
    fire_only = fields.Boolean('Fire pumps only')
    active = fields.Boolean(default=True)
