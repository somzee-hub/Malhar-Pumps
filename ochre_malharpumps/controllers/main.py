import json

from odoo import http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request

from ..models.common import param

LIMITS = {'vibration': (0, 100), 'bearing_temp': (-20, 250), 'current': (0, 2000)}

TOOLS = [
    {'name': 'ask_factory', 'description': 'Answer a question about the pump factory from live Odoo records: late orders, shortages, margin, scrap, job work, stock, payments, machines, tests, drawings, service.',
     'inputSchema': {'type': 'object', 'properties': {'question': {'type': 'string'}}, 'required': ['question']}},
    {'name': 'get_forecast', 'description': 'One forecast table: delivery, material, cost, quality, stock, jobwork, vendor or monitor.',
     'inputSchema': {'type': 'object', 'properties': {'topic': {'type': 'string', 'enum': ['delivery', 'material', 'cost', 'quality', 'stock', 'jobwork', 'vendor', 'monitor']}}, 'required': ['topic']}},
]
WRITE_TOOLS = [
    {'name': 'create_rfqs', 'description': 'Create the missing requests for quotation of a works order.',
     'inputSchema': {'type': 'object', 'properties': {'works_order': {'type': 'string', 'description': 'For example WO/2026/012'}}, 'required': ['works_order']}},
    {'name': 'move_to_next_stage', 'description': 'Move a works order to its next stage. Stage checks still apply.',
     'inputSchema': {'type': 'object', 'properties': {'works_order': {'type': 'string'}}, 'required': ['works_order']}},
    {'name': 'add_follow_up', 'description': 'Add a follow up activity for tomorrow on a works order.',
     'inputSchema': {'type': 'object', 'properties': {'works_order': {'type': 'string'}}, 'required': ['works_order']}},
]
WRITE_KEYS = {'create_rfqs': 'rfq', 'move_to_next_stage': 'next', 'add_follow_up': 'remind'}


class MalharController(http.Controller):

    # ------------------------------------------------------------------ sensor kit
    @http.route('/malhar/monitor/<string:token>', type='http', auth='public', methods=['POST'], csrf=False, save_session=False)
    def monitor(self, token, **kw):
        """Body: {"vibration": 2.4, "bearing_temp": 61, "current": 74}"""
        kit = request.env['mp.monitor'].sudo().search([('token', '=', token)], limit=1) if len(token) == 32 else None
        if not kit:
            return request.make_json_response({'error': 'unknown kit'}, status=404)
        try:
            body = request.get_json_data()
            vals = {k: float(body[k]) for k in LIMITS if k in body}
        except (ValueError, TypeError, KeyError):
            return request.make_json_response({'error': 'send numbers as JSON'}, status=400)
        if not vals or any(not (LIMITS[k][0] <= v <= LIMITS[k][1]) for k, v in vals.items()):
            return request.make_json_response({'error': 'reading missing or out of range'}, status=400)
        last = kit.reading_ids[:1]
        vals = {k: vals.get(k, last[k] if last else 0.0) for k in LIMITS}
        kit._add_reading(vals)
        return request.make_json_response({'state': {'zalarm': 'alarm'}.get(kit.state, kit.state), 'note': kit.note})

    # ------------------------------------------------------------------ MCP for AI assistants
    @http.route('/malhar/mcp', type='http', auth='bearer', bearer_scope='rpc', methods=['POST'], csrf=False, save_session=False, readonly=False)
    def mcp(self, **kw):
        """Model Context Protocol over HTTP. Sign in with an Odoo API key; the user's own access rights apply."""
        try:
            msg = request.get_json_data()
        except ValueError:
            return self._rpc(None, error=(-32700, 'Parse error'))
        if not isinstance(msg, dict):
            return self._rpc(None, error=(-32600, 'Send one request at a time'))
        mid, method, params = msg.get('id'), msg.get('method'), msg.get('params') or {}
        if mid is None:
            return request.make_response('', status=202)
        write = param(request.env, 'mcp_write') == 1
        if method == 'initialize':
            return self._rpc(mid, {'protocolVersion': params.get('protocolVersion') or '2025-03-26', 'capabilities': {'tools': {}},
                                   'serverInfo': {'name': 'malhar-pumps', 'version': '1.0'}})
        if method == 'ping':
            return self._rpc(mid, {})
        if method == 'tools/list':
            return self._rpc(mid, {'tools': TOOLS + (WRITE_TOOLS if write else [])})
        if method == 'tools/call':
            name, args = params.get('name'), params.get('arguments') or {}
            try:
                with request.env.cr.savepoint():
                    return self._rpc(mid, {'content': [{'type': 'text', 'text': self._call(name, args, write)}]})
            except (UserError, AccessError, ValidationError) as e:
                return self._rpc(mid, {'content': [{'type': 'text', 'text': str(e.args[0] if e.args else e)}], 'isError': True})
        return self._rpc(mid, error=(-32601, 'Method not found'))

    def _rpc(self, mid, result=None, error=None):
        out = {'jsonrpc': '2.0', 'id': mid}
        if error:
            out['error'] = {'code': error[0], 'message': error[1]}
        else:
            out['result'] = result
        return request.make_json_response(out)

    def _call(self, name, args, write):
        env = request.env
        if not env.user.has_group('ochre_malharpumps.group_user') and not env.user.has_group('ochre_malharpumps.group_director'):
            raise AccessError('This user has no Malhar Pumps role.')
        if name == 'ask_factory':
            return self._text(env['mp.ask'].ask(args.get('question')))
        if name == 'get_forecast' and args.get('topic') in TOOLS[1]['inputSchema']['properties']['topic']['enum']:
            sec = getattr(env['mp.predict'], 'sec_%s' % args['topic'])()
            return self._text({'text': '', 'sections': [sec]}) if sec else 'No access to these figures.'
        if name in WRITE_KEYS and write:
            job = env['mp.job'].search([('name', '=', args.get('works_order'))], limit=1)
            if not job:
                raise UserError('Works order not found: %s' % args.get('works_order'))
            return env['mp.ask'].run(WRITE_KEYS[name], job.id)['text']
        raise UserError('Unknown tool: %s' % name)

    def _text(self, ans):
        base = request.env['ir.config_parameter'].sudo().get_str('web.base.url', '')
        out = [ans['text']] if ans['text'] else []
        for s in ans['sections']:
            out.append(s['line'])
            out += [json.dumps(dict(zip(s['cols'], r['cells']), link='%s/odoo/%s/%s' % (base, r['model'], r['id']) if r['id'] else ''), ensure_ascii=False) for r in s['rows'][:60]]
        return '\n'.join(o for o in out if o)
