const values = new Map();
globalThis.window = {
  addEventListener: () => {},
  setInterval: () => 1,
};
globalThis.document = {
  addEventListener: () => {},
  visibilityState: 'visible',
};
globalThis.location = {
  pathname: '/backoffice/inventory/products',
  search: '',
};
Object.defineProperty(globalThis, 'navigator', {
  value: { sendBeacon: () => false },
  configurable: true,
});
globalThis.sessionStorage = {
  getItem: key => values.get(key) ?? null,
  setItem: (key, value) => values.set(key, String(value)),
  removeItem: key => values.delete(key),
};

const telemetry = await import('../src/services/telemetry.js');
const producers = await import('../src/services/inventory-telemetry.js');

telemetry.initializeTelemetry({ id: 'telemetry-capture-user', role: 'operator' });
telemetry.clearTelemetryQueue();

const ingredient = {
  id: 1,
  sku: 'ING-BEEF-001',
  category: 'meat',
  minimum_stock: 10,
};

producers.emitInboundOrderCreated({
  id: 1001,
  location_id: 1,
  quantity: 10,
  unit_price: 4.5,
  supplier_id: 'supplier-capture-01',
}, ingredient);

producers.emitIngredientPriceVariance({
  location_id: 1,
  expected_unit_price: 4.25,
  unit_price: 4.5,
}, ingredient);

producers.emitStockWasteRegistered({
  location_id: 1,
  quantity: 2,
  unit_price: 4.25,
  waste_reason: 'expired',
}, ingredient);

producers.emitStockThresholdTriggered({
  location_id: 1,
  quantity: 3,
}, ingredient, 12, 9, 2.25);

producers.emitDirectStockEditRejected(
  1,
  ingredient,
  5,
  'no_order_reference',
);

const recorded = [];
const events = await telemetry.flushTelemetryQueue(async (_endpoint, options) => {
  recorded.push(JSON.parse(options.body));
  return { ok: true };
});

if (events.length !== 5) {
  throw new Error(`Expected 5 telemetry events, captured ${events.length}`);
}

if (events.some(event => event.properties.locationId !== 'COL-01' || event.properties.productCategory !== 'carne')) {
  throw new Error('Telemetry must keep the location and category codes of the telemetry plan.');
}

console.log(JSON.stringify(events, null, 2));
