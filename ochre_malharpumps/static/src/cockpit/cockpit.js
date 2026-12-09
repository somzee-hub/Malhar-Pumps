import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

export class WorksCockpit extends Component {
    static template = "ochre_malharpumps.Cockpit";
    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.state = proxy({ data: null, loading: true });
        onWillStart(async () => {
            await this.load();
        });
    }

    async load() {
        this.state.loading = true;
        this.state.data = await this.orm.call("mp.dashboard", "get_data", []);
        this.state.loading = false;
    }

    open(tile) {
        if (!tile.model) {
            return;
        }
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: tile.label,
            res_model: tile.model,
            views: [[false, "list"], [false, "form"]],
            domain: [["id", "in", tile.ids]],
            target: "current",
        });
    }

    openStage(stage) {
        this.open({ label: stage.label, model: "mp.job", ids: stage.ids });
    }

    openJob(id) {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "mp.job",
            res_id: id,
            views: [[false, "form"]],
            target: "current",
        });
    }
}

registry.category("actions").add("ochre_malharpumps.cockpit", WorksCockpit);
