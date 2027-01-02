"""Individually approved, committed sale intents for the manual no-database flow.

Only the explicit registry below is executable. This is not an arbitrary-package
publisher. Outcomes are reconciled by the operator with the master catalog.
"""
import hashlib
import json
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
import requests
from flask import abort, request, session, url_for, Response
from ebay_listing import LISTING_SCOPE, validate_listing
from ebay_publish import PublishError, post, verify, CREATE_QUERY
from resale_workflow import find_existing, check_observed
from listing_terms import selected_policies

APPROVED = {
    'duck-hunter-2027-003': ('duck-hunter-2027-003.json', 'MW-2027-003', '59.95', '2027-01-05T12:00:00Z'),
    'gingerbread-vendor-2027-004': ('gingerbread-vendor-2027-004.json', 'MW-2027-004', '39.95', '2027-01-05T12:00:00Z'),
    'floral-frame-2027-002': ('floral-frame-2027-002.json', 'MW-2027-002', '32.95', '2027-01-04T12:00:00Z'),
    'beethoven-wagner-2027-001': ('beethoven-wagner-2027-001.json', 'MW-2027-001', '44.95', '2027-01-03T12:00:00Z'),
    'dansk-mugs-450': ('dansk-mugs-450.json', 'MW-2026-450', '21.95', '2027-01-02T12:00:00Z'),
    'trivet-439': ('trivet-439.json', 'MW-2026-439', '8.95', '2027-01-02T12:00:00Z'),
    'kitchen-tray-440': ('kitchen-tray-440.json', 'MW-2026-440', '16.95', '2027-01-03T12:00:00Z'),
    'mistletoe-441': ('mistletoe-441.json', 'MW-2026-441', '7.95', '2027-01-04T12:00:00Z'),
    'fiesta-pitcher-442': ('fiesta-pitcher-442.json', 'MW-2026-442', '29.95', '2027-01-01T12:00:00Z'),
    'gershwin-songbook-438': ('gershwin-songbook-438.json', 'MW-2026-438', '19.95', '2026-12-31T12:00:00Z'),
    'megababe-dust-puff-436': ('megababe-dust-puff-436.json', 'MW-2026-436', '8.95', '2026-12-28T12:00:00Z'),
    'blush-infinity-scarf-434': ('blush-infinity-scarf-434.json', 'MW-2026-434', '11.95', '2026-12-27T12:00:00Z'),
    'wall-sconce-204': ('wall-sconce-204.json', 'MW-2026-204', '29.95', '2026-12-26T12:00:00Z'),
    'floral-clip-205': ('floral-clip-205.json', 'MW-2026-205', '19.95', '2026-12-25T12:00:00Z'),
    'libbey-bubble-dot-412': ('libbey-bubble-dot-412.json', 'MW-2026-412', '14.95', '2026-12-22T12:00:00Z'),
    'norleans-plate-409': ('norleans-plate-409.json', 'MW-2026-409', '12.95', '2026-12-22T12:00:00Z'),
    'oxford-plate-410': ('oxford-plate-410.json', 'MW-2026-410', '7.95', '2026-12-23T12:00:00Z'),
    'floral-casserole-408': ('floral-casserole-408.json', 'MW-2026-408', '24.95', '2026-12-22T12:00:00Z'),
    'silesia-144': ('silesia-144.json', 'MW-2026-144', '79.95', '2026-12-16T12:00:00Z'),
    'usa88-415': ('usa88-415.json', 'MW-2026-415', '24.95', '2026-12-16T12:00:00Z'),
    'jolson-414': ('jolson-414.json', 'MW-2026-414', '24.95', '2026-12-14T12:00:00Z'),
    'coach-anna-413': ('coach-anna-413.json', 'MW-2026-413', '79.95', '2026-12-15T12:00:00Z'),
    'coach-rowan-405': ('coach-rowan-405.json', 'MW-2026-405', '74.95', '2026-12-15T12:00:00Z'),
    'goodman-411': ('goodman-411.json', 'MW-2026-411', '29.95', '2026-12-13T12:00:00Z'),
    'see-n-say-407': ('see-n-say-407.json', 'MW-2026-407', '12.95', '2026-12-11T12:00:00Z'),
    'fodeco-406': ('fodeco-406.json', 'MW-2026-406', '17.95', '2026-12-10T12:00:00Z'),
    'apollo-756-78-0047': ('apollo-756-78-0047.json', '78-0047', '21.95', '2026-12-09T12:00:00Z'),
    'columbia-e4257-78-0003': ('columbia-e4257-78-0003.json', '78-0003', '39.95', '2026-12-08T12:00:00Z'),
    'woodfield-156-dec13': ('woodfield-156-dec13.json', 'MW-2026-156', '19.95', '2026-12-13T12:00:00Z'),
    'leaf-plates-404': ('leaf-plates-404.json', 'MW-2026-404', '79.95', '2026-12-12T12:00:00Z'),
    'carving-257': ('carving-257.json', 'MW-2026-257', '19.95', '2026-12-11T12:00:00Z'),
    'steak-knives-256': ('steak-knives-256.json', 'MW-2026-256', '22.95', '2026-12-10T12:00:00Z'),
    'ashtray-258': ('ashtray-258.json', 'MW-2026-258', '24.95', '2026-12-09T12:00:00Z'),
    'rushmore-163': ('rushmore-163.json', 'MW-2026-163', '19.95', '2026-12-08T12:00:00Z'),
    'emig-167': ('emig-167.json', 'MW-2026-167', '17.95', '2026-12-07T12:00:00Z'),
    'blue-rocks-398': ('blue-rocks-398.json', 'MW-2026-398', '19.95', '2026-12-08T12:00:00Z'),
    'leaves-397': ('leaves-397.json', 'MW-2026-397', '14.95', '2026-12-07T12:00:00Z'),
    'paula-396': ('paula-396.json', 'MW-2026-396', '24.95', '2026-12-06T12:00:00Z'),
    'castelli-395': ('castelli-395.json', 'MW-2026-395', '24.95', '2026-12-05T12:00:00Z'),
    'turquoise-bowl-394': ('turquoise-bowl-394.json', 'MW-2026-394', '39.95', '2026-12-04T12:00:00Z'),
    'toner-393': ('toner-393.json', 'MW-2026-393', '19.95', '2026-12-03T12:00:00Z'),
    'michigan-postcards-392': ('michigan-postcards-392.json', 'MW-2026-392', '16.95', '2026-12-03T12:00:00Z'),
    'knotts-391': ('knotts-391.json', 'MW-2026-391', '29.95', '2026-12-03T12:00:00Z'),
    'plaque-390': ('plaque-390.json', 'MW-2026-390', '9.95', '2026-12-06T12:00:00Z'),
    'scarf-389': ('scarf-389.json', 'MW-2026-389', '14.95', '2026-12-05T12:00:00Z'),
    'gratin-388': ('gratin-388.json', 'MW-2026-388', '29.95', '2026-12-03T12:00:00Z'),
    'mk-387': ('mk-387.json', 'MW-2026-387', '29.95', '2026-12-02T12:00:00Z'),
    'mikasa-345': ('mikasa-345.json', 'MW-2026-345', '79.95', '2026-12-01T12:00:00Z'),
    'hazel-atlas-pink-346': ('hazel-atlas-pink-346.json', 'MW-2026-346', '22.95', '2026-11-30T12:00:00Z'),
    'hazel-atlas-347': ('hazel-atlas-347.json', 'MW-2026-347', '21.95', '2026-12-06T12:00:00Z'),
    'rogers-386': ('rogers-386.json', 'MW-2026-386', '24.95', '2026-12-05T12:00:00Z'),
    'sheffield-385': ('sheffield-385.json', 'MW-2026-385', '14.95', '2026-12-04T12:00:00Z'),
    'oneida-384': ('oneida-384.json', 'MW-2026-384', '12.95', '2026-12-03T12:00:00Z'),
    'sheridan-383': ('sheridan-383.json', 'MW-2026-383', '12.95', '2026-12-02T12:00:00Z'),
    'spain-380': ('spain-380.json', 'MW-2026-380', '49.95', '2026-11-30T12:00:00Z'),
    'buster-379': ('buster-379.json', 'MW-2026-379', '29.95', '2026-12-01T12:00:00Z'),
    'mule-378': ('mule-378.json', 'MW-2026-378', '49.95', '2026-11-29T12:00:00Z'),
    'columbus-377': ('columbus-377.json', 'MW-2026-377', '59.95', '2026-11-28T12:00:00Z'),
    'jos-bank-376': ('jos-bank-376.json', 'MW-2026-376', '19.95', '2026-11-27T12:00:00Z'),
    'paisley-375': ('paisley-375.json', 'MW-2026-375', '14.95', '2026-11-27T12:00:00Z'),
    'stronghold-374': ('stronghold-374.json', 'MW-2026-374', '24.95', '2026-11-27T12:00:00Z'),
    'apt-nine-372': ('apt-nine-372.json', 'MW-2026-372', '14.95', '2026-11-27T12:00:00Z'),
    'thomas-dean-373': ('thomas-dean-373.json', 'MW-2026-373', '24.95', '2026-11-27T12:00:00Z'),
    'william-tell-367': ('william-tell-367.json', 'MW-2026-367', '44.95', '2026-12-02T12:00:00Z'),
    'morse-code-366': ('morse-code-366.json', 'MW-2026-366', '24.95', '2026-12-01T12:00:00Z'),
    'seuss-lot-365': ('seuss-lot-365.json', 'MW-2026-365', '14.95', '2026-11-30T12:00:00Z'),
    'salem-north-star-364': ('salem-north-star-364.json', 'MW-2026-364', '19.95', '2026-11-29T12:00:00Z'),
    'catchall-tray-363': ('catchall-tray-363.json', 'MW-2026-363', '12.95', '2026-11-29T12:00:00Z'),
    'givenchy-361': ('givenchy-361.json', 'MW-2026-361', '44.95', '2026-11-28T12:00:00Z'),
    'silk-pocket-squares-362': ('silk-pocket-squares-362.json', 'MW-2026-362', '32.95', '2026-11-28T12:00:00Z'),
    'surrealist-clock-360': ('surrealist-clock-360.json', 'MW-2026-360', '179.95', '2026-11-24T12:00:00Z'),
    'meadowbrook-359': ('meadowbrook-359.json', 'MW-2026-359', '9.95', '2026-11-29T12:00:00Z'),
    'oval-358': ('oval-358.json', 'MW-2026-358', '14.95', '2026-11-28T12:00:00Z'),
    'butter-357': ('butter-357.json', 'MW-2026-357', '11.95', '2026-11-26T12:00:00Z'),
    'champagne-295': ('champagne-295.json', 'MW-2026-295', '18.95', '2026-11-24T12:00:00Z'),
    'mexico-294': ('mexico-294.json', 'MW-2026-294', '19.95', '2026-11-25T12:00:00Z'),
    'eurorails-356': ('eurorails-356.json', 'MW-2026-356', '39.95', '2026-11-22T12:00:00Z'),
    'nutmeg-344': ('nutmeg-344.json', 'MW-2026-344', '6.95', '2026-11-30T12:00:00Z'),
    'child-343': ('child-343.json', 'MW-2026-343', '2.95', '2026-11-29T12:00:00Z'),
    'decorating-342': ('decorating-342.json', 'MW-2026-342', '14.95', '2026-11-28T12:00:00Z'),
    'wholefoods-232': ('wholefoods-232.json', 'MW-2026-232', '4.95', '2026-11-27T12:00:00Z'),
    'silver-palate-233': ('silver-palate-233.json', 'MW-2026-233', '4.95', '2026-11-26T12:00:00Z'),
    'swedish-341': ('swedish-341.json', 'MW-2026-341', '19.95', '2026-11-25T12:00:00Z'),
    'unvanquished-340': ('unvanquished-340.json', 'MW-2026-340', '7.95', '2026-11-24T12:00:00Z'),
    'austen-339': ('austen-339.json', 'MW-2026-339', '39.95', '2026-11-23T12:00:00Z'),
    'hemingway-338': ('hemingway-338.json', 'MW-2026-338', '8.95', '2026-11-22T12:00:00Z'),
    'nightingale-337': ('nightingale-337.json', 'MW-2026-337', '9.95', '2026-11-21T12:00:00Z'),
    'sverige-336': ('sverige-336.json', 'MW-2026-336', '14.95', '2026-11-20T12:00:00Z'),
    'mms-335': ('mms-record-lot.json', 'MW-2026-335', '49.95', '2026-11-19T12:00:00Z'),
    'wrecker-334': ('the-wrecker.json', 'MW-2026-334', '9.95', '2026-11-18T12:00:00Z'),
    'fifty-333': ('fifty-famous-stories.json', 'MW-2026-333', '5.95', '2026-11-19T12:00:00Z'),
    'balfour-332': ('david-balfour.json', 'MW-2026-332', '9.95', '2026-11-18T12:00:00Z'),
    'beau-331': ('beau-geste.json', 'MW-2026-331', '9.95', '2026-11-17T12:00:00Z'),
    'kidnapped-330': ('kidnapped.json', 'MW-2026-330', '9.95', '2026-11-22T12:00:00Z'),
    'trinity-329': ('day-of-trinity.json', 'MW-2026-329', '9.95', '2026-11-21T12:00:00Z'),
    'webster-328': ('websters-dictionary.json', 'MW-2026-328', '7.95', '2026-11-20T12:00:00Z'),
    'poetry-327': ('renaissance-poetry.json', 'MW-2026-327', '5.95', '2026-11-19T12:00:00Z'),
    'operas-326': ('great-operas.json', 'MW-2026-326', '14.95', '2026-11-18T12:00:00Z'),
    'fowles-325': ('french-lieutenants-woman.json', 'MW-2026-325', '7.95', '2026-11-17T12:00:00Z'),
    'lincoln-324': ('lincolns-sons.json', 'MW-2026-324', '9.95', '2026-11-22T12:00:00Z'),
    'spirits-226': ('wines-spirits.json', 'MW-2026-226', '14.95', '2026-11-18T12:00:00Z'),
    'china-227': ('cooking-china.json', 'MW-2026-227', '19.95', '2026-11-17T12:00:00Z'),
    'mug-321': ('room-essentials-mug.json', 'MW-2026-321', '8.95', '2026-11-17T12:00:00Z'),
    'babbitt-292': ('babbitt.json', 'MW-2026-292', '19.95', '2026-11-18T12:00:00Z'),
    'chile-291': ('green-chile-bible.json', 'MW-2026-291', '4.95', '2026-11-19T12:00:00Z'),
    'betty-323': ('betty-smith-omnibus.json', 'MW-2026-323', '7.95', '2026-11-16T12:00:00Z'),
    'mothers-322': ('mothers-encyclopedia.json', 'MW-2026-322', '19.95', '2026-11-22T12:00:00Z'),
    'wine-290': ('world-atlas-wine.json', 'MW-2026-290', '7.95', '2026-11-21T12:00:00Z'),
    'mcgee-293': ('on-food-and-cooking.json', 'MW-2026-293', '12.95', '2026-11-20T12:00:00Z'),
}
LOCK = threading.Lock()


def load_approval(code):
    if code not in APPROVED:
        raise PublishError('No approved item exists at this address.')
    filename, sku, price, start = APPROVED[code]
    record = json.loads((Path(__file__).parent / 'approved' / filename).read_text())
    item = record['listing']
    sha = hashlib.sha256(json.dumps(item, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    if sha != record['payload_sha256'] or item['sku'] != sku or item['listingItems']['items'][0]['itemTerms']['pricingTerms']['fixedPrice'] != price or item['listingTerms']['lifecycleTerms']['scheduledToStartAt'] != start:
        raise PublishError('The committed item does not match its approved price and publication time.')
    return record


def submit(code, token, http=None, now=None):
    if not LOCK.acquire(blocking=False):
        raise PublishError('An approved submission is running. Wait for its receipt.')
    try:
        record = load_approval(code)
        item = record['listing']
        http = http or requests.Session()
        existing = find_existing(token, item['sku'], http)
        if existing:
            observed = verify(token, existing[0], http)
            check_observed(item, observed)
            return {'created': False, 'sku': item['sku'], 'listing_id': existing[0], 'observed': observed, 'message': 'Existing matching listing verified; no new listing created.'}
        when = datetime.fromisoformat(item['listingTerms']['lifecycleTerms']['scheduledToStartAt'].replace('Z', '+00:00'))
        if when <= (now or datetime.now(timezone.utc)):
            raise PublishError('The approved time has passed. Choose a new day in chat before any submission.')
        policies = selected_policies(token, item, http)
        if not all('calculated shipping paid by buyer' in x for x in policies['shipping'] if not x.startswith('Handling:')) or '30 day' not in policies['returns'] or 'buyer' not in policies['returns']:
            raise PublishError('Shipping or returns differ from the disclosed terms. Review them before submission.')
        checked = validate_listing(token, item, http)
        if not checked['ok']:
            raise PublishError('eBay validation failed. Nothing was submitted. ' + ' '.join(checked['errors']))
        # Reuse this exact committed key and payload. Never generate retry keys.
        operation = post(token, CREATE_QUERY, {'input': item}, http).get('createListing') or {}
        listing_id = (operation.get('listing') or {}).get('listingId')
        if operation.get('__typename') != 'CreateListingSuccess' or not listing_id:
            raise PublishError('eBay did not confirm creation. Check Seller Hub before another attempt; do not replace the saved creation key.')
        result = {'created': True, 'sku': item['sku'], 'listing_id': listing_id, 'observed': None, 'validation': checked, 'policies': policies,
                  'message': 'eBay accepted creation. Current-state verification is pending.'}
        try:
            observed = verify(token, listing_id, http)
            check_observed(item, observed)
        except PublishError:
            return result
        result.update(observed=observed, message='eBay creation accepted and approved details verified.')
        return result
    finally:
        LOCK.release()


def register(app, page, access_token, tokens, configured):
    @app.get('/publish/approved')
    def approved_home():
        records = [(code, load_approval(code)) for code in APPROVED]
        return page('Approved listings', '''
<p>Open an item to check its approved price, publication day and eBay result. Only individually approved items are available here.</p>
<ul>{% for code, record in records %}<li><a href="{{ url_for('publish_approved', code=code) }}">{{ record.inventory_id }} — {{ record.listing.product.title }}</a><br>${{ record.price_disclosed }} · {{ record.publication_label }}</li>{% endfor %}</ul>
<p>Scheduling checks eBay for an existing listing before creating one. Download the receipt after submission; catalog updates are completed separately.</p>''', records=records)

    @app.route('/publish/approved/<code>', methods=['GET', 'POST'])
    def publish_approved(code):
        try:
            approved = load_approval(code)
        except (PublishError, KeyError, OSError, ValueError):
            abort(404, 'Approved listing unavailable.')
        token = access_token() if configured() else None
        entry = tokens.get(session.get('sid'), {})
        authorized = bool(token) and LISTING_SCOPE in entry.get('scope', '').split()
        session.setdefault('approved_csrf', secrets.token_urlsafe(32))
        if request.method == 'POST':
            if not authorized:
                abort(401, 'Connect eBay for listing checks, then return here.')
            if not secrets.compare_digest(session['approved_csrf'], request.form.get('csrf', '')):
                abort(403, 'Reload before submitting.')
            try:
                result = submit(code, token)
            except PublishError as exc:
                return page('Approved listing needs attention', '<p>{{ error }}</p>', error=str(exc)), 409
            entry.setdefault('approved_receipts', {})[code] = result
            life = (result.get('observed') or {}).get('listingTerms', {}).get('lifecycleTerms', {})
            return page('Approved listing result', '''
<p>{{ result.message }}</p><p>Catalog number: {{ result.sku }}</p><p>eBay listing ID: <strong>{{ result.listing_id }}</strong></p>
<p>Observed status: {{ life.listingStatus or 'Verification pending' }}</p><p>Observed start: {{ life.startAt or 'Not returned' }}</p>
<p><a href="https://www.ebay.com/itm/{{ result.listing_id }}">Open eBay listing</a></p>
<p><a href="{{ url_for('approved_receipt', code=code) }}">Download receipt</a></p>
<p>Reconcile this receipt with the master catalog. Do not create another listing for this item.</p>''', result=result, life=life, code=code)
        return page('Schedule approved item', '''
<p><strong>{{ approved.listing.product.title }}</strong></p><p>{{ approved.inventory_id }}</p>
<p>Approved price: <strong>${{ approved.price_disclosed }}</strong> {{ approved.get('shipping_description', 'plus buyer-paid calculated USPS Ground Advantage shipping') }}. Best Offer enabled; automatic acceptance and decline off. 30-day buyer-paid returns.</p>
<p>Approved start: <strong>{{ approved.get('publication_label', 'Tuesday, November 17, 2026 at 7 a.m. Eastern') }}</strong>.</p>
{% if authorized %}<form method="post"><input type="hidden" name="csrf" value="{{ csrf }}"><button>Schedule the approved item</button></form>
{% else %}<p><a href="{{ url_for('login', validation='1') }}">Connect eBay for listing checks</a>, then return to this page.</p>{% endif %}
<p>This manual flow uses a committed item-specific creation key and eBay duplicate checks. Receipts remain in memory until downloaded; catalog reconciliation is handled in chat.</p>''', approved=approved, authorized=authorized, csrf=session['approved_csrf'])

    @app.get('/publish/approved/<code>/receipt')
    def approved_receipt(code):
        if not access_token():
            abort(401)
        record = tokens.get(session.get('sid'), {}).get('approved_receipts', {}).get(code)
        if not record:
            abort(404)
        return Response(json.dumps(record, indent=2), mimetype='application/json', headers={'Cache-Control': 'no-store', 'Content-Disposition': 'attachment; filename="' + record['sku'] + '_schedule_receipt.json"'})
