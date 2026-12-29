from odoo import api, fields, models


class DemoRecord(models.Model):
    _name = 'mp.demo.record'
    _description = 'Record created by the demo scenario'

    res_model = fields.Char(required=True, index=True)
    res_id = fields.Integer(required=True, index=True)


class Demo(models.AbstractModel):
    _name = 'mp.demo'
    _description = 'Malhar Pumps demo entry points'

    @api.model
    def load_demo(self):
        from .. import demo_loader, hooks
        hooks._setup_users(self.env)
        return demo_loader.load(self.env)

    @api.model
    def remove_demo(self):
        from .. import demo_loader
        return demo_loader.unload(self.env)
