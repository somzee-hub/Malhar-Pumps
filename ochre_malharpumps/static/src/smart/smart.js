import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

function openRecord(action, row) {
    if (row.id) {
        action.doAction({ type: "ir.actions.act_window", res_model: row.model, res_id: row.id, views: [[false, "form"]], target: "current" });
    }
}

export class Predictions extends Component {
    static template = "ochre_malharpumps.Predictions";
    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ data: null, tab: null });
        onWillStart(() => this.load());
    }
    async load() {
        const data = await this.orm.call("mp.predict", "get_screen", []);
        this.state.data = data;
        if (!this.state.tab) {
            this.state.tab = data.sections[0].key;
        }
    }
    get section() {
        return this.state.data.sections.find((s) => s.key === this.state.tab);
    }
    pick(key) {
        this.state.tab = key;
    }
    open(row) {
        openRecord(this.action, row);
    }
}

export class AskFactory extends Component {
    static template = "ochre_malharpumps.AskFactory";
    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ q: "", busy: false, start: null, log: [] });
        this.seq = 0;
        onWillStart(async () => {
            this.state.start = await this.orm.call("mp.ask", "get_start", []);
        });
    }
    onKey(ev) {
        if (ev.key === "Enter" && !ev.isComposing) {
            this.send();
        }
    }
    use(text) {
        this.state.q = text;
        this.send();
    }
    async send() {
        const q = this.state.q.trim();
        if (!q || this.state.busy) {
            return;
        }
        this.state.busy = true;
        try {
            const a = await this.orm.call("mp.ask", "ask", [q]);
            this.state.log.unshift({ key: ++this.seq, q, a, done: false });
            this.state.q = "";
        } finally {
            this.state.busy = false;
        }
    }
    async run(item) {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        try {
            const a = await this.orm.call("mp.ask", "run", [item.a.action.key, item.a.action.id]);
            item.done = true;
            this.state.log.unshift({ key: ++this.seq, q: item.a.action.label, a, done: false });
        } finally {
            this.state.busy = false;
        }
    }
    open(row) {
        openRecord(this.action, row);
    }
}

export class ShopPlanner extends Component {
    static template = "ochre_malharpumps.ShopPlanner";
    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = proxy({ board: null, mode: "machine", start: false, over: "" });
        this.drag = null;
        onWillStart(() => this.load());
    }
    async load() {
        this.state.board = await this.orm.call("mp.planner", "get_board", [this.state.mode, this.state.start]);
    }
    async setMode(mode) {
        this.state.mode = mode;
        await this.load();
    }
    async shift(days) {
        const base = new Date(this.state.board.days[0].key + "T12:00:00Z");
        base.setUTCDate(base.getUTCDate() + days);
        this.state.start = days ? base.toISOString().slice(0, 10) : false;
        await this.load();
    }
    cards(row, day) {
        return this.state.board.cards.filter((c) => c.row === row && c.day === day);
    }
    get waiting() {
        return this.state.board.cards.filter((c) => !c.day);
    }
    load_of(row, day) {
        return this.state.board.load[`${row}|${day}`] || 0;
    }
    hours(card) {
        return (card.minutes / 60).toFixed(1).replace(".0", "") + " h";
    }
    onDragStart(ev, card) {
        this.drag = card;
        ev.dataTransfer.effectAllowed = "move";
        ev.dataTransfer.setData("text/plain", String(card.id));
    }
    onDragOver(ev, key) {
        if (this.drag) {
            ev.preventDefault();
            this.state.over = key;
        }
    }
    async onDrop(ev, row, day) {
        ev.preventDefault();
        const card = this.drag;
        this.drag = null;
        this.state.over = "";
        if (!card) {
            return;
        }
        try {
            await this.orm.call("mp.planner", "move_card", [card.model, card.id, this.state.mode, row, day]);
        } finally {
            await this.load();
        }
    }
    async toggleShift(ev, card) {
        ev.stopPropagation();
        await this.orm.call("mp.planner", "toggle_shift", [card.id]);
        await this.load();
    }
    async autoPlan() {
        const n = await this.orm.call("mp.planner", "auto_plan", []);
        this.notification.add(`${n} job cards planned.`, { type: "success" });
        await this.load();
    }
    open(card) {
        openRecord(this.action, card);
    }
}

registry.category("actions").add("ochre_malharpumps.predictions", Predictions);
registry.category("actions").add("ochre_malharpumps.ask", AskFactory);
registry.category("actions").add("ochre_malharpumps.planner", ShopPlanner);
