from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.common import is_director

WAITING = """1. gaurang: Dahej Tank Terminals quotation at 16.2% margin, below the 18% floor. kunal cannot confirm it. Approve the margin, then kunal confirms: the works order, project, manufacturing orders and job cards open together.
2. hetal: Kalupur Logistics Park, record the advance. kunal then moves it to Datasheet and Drawings. Unjha Spice is already paid: riya moves it.
3. bhavin: Pune Paints GA drawing, with the customer 19 days. jigar sent it, so he cannot record the approval. bhavin records it, releases the production drawing and moves the order to Material Planning.
4. dharmesh: Narmada Agro, SiC mechanical seals not ordered. Create RFQs raises the Seal Tech request in one click. Rajkot castings are late.
5. hardik: Saurashtra Life Sciences unit 07 failed on head. Open retest, enter a head of 23.4 m, Record test; ketan moves the order to QC and hardik ticks the four final QC checks.
6. gaurang: Riverfront Heights, try the Director override. Refused: third-party inspection has no override. hardik records the inspection, ketan releases.
7. hetal: Shree Ambica, record the balance before dispatch. dharmesh enters LR and e-way bill and dispatches: the tax invoice is raised. Cash blocked moves on the cockpit.
8. mitesh: Sanand Auto breakdown, critical and past SLA. Start, write the resolution, Resolve, print the service report. chirag: AMC renewal opportunity is already in the pipeline.
9. chirag: Tapi Steel, warranty ends in about 25 days on 6 pumps. Raise the AMC offer from the installed pumps list.
10. gaurang: Give Access, make falguni Support, view only, and read the preview."""


class DemoWizard(models.TransientModel):
    _name = 'mp.demo.wizard'
    _description = 'Demo data'

    demo_loaded = fields.Boolean(compute='_compute_status')
    record_count = fields.Integer(compute='_compute_status')
    job_count = fields.Integer(compute='_compute_status')
    waiting = fields.Text(default=WAITING, readonly=True)

    def _compute_status(self):
        n = self.env['mp.demo.record'].sudo().search_count([])
        jobs = self.env['mp.job'].sudo().search_count([])
        for w in self:
            w.demo_loaded = bool(n)
            w.record_count = n
            w.job_count = jobs

    def _check(self):
        if not is_director(self.env) and not self.env.user.has_group('base.group_system'):
            raise UserError(self.env._('Only a Director or the Ochre administrator can load or remove demo data.'))

    def _reopen(self):
        return {'type': 'ir.actions.act_window', 'res_model': 'mp.demo.wizard', 'view_mode': 'form', 'target': 'new',
                'name': self.env._('Demo data')}

    def action_load(self):
        self._check()
        if self.env['mp.job'].sudo().search_count([]):
            raise UserError(self.env._('Works orders already exist. Remove the demo data first, or load on an empty database.'))
        self.env['mp.demo'].sudo().load_demo()
        return self._reopen()

    def action_reload(self):
        self._check()
        self.env['mp.demo'].sudo().remove_demo()
        if self.env['mp.job'].sudo().search_count([]):
            raise UserError(self.env._('Works orders that are not demo data exist. Reload stops here; the demo was removed.'))
        self.env['mp.demo'].sudo().load_demo()
        return self._reopen()

    def action_unload(self):
        self._check()
        self.env['mp.demo'].sudo().remove_demo()
        return self._reopen()
