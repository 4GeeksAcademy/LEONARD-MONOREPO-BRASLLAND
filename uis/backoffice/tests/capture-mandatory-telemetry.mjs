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

const ingredient = { id: 1, sku: 'BRS-BEEF-001', category: 'meat', unit: 'kg', minimum_stock: 10 };
const order = { id: 1001, location_id: 1, quantity: 10, unit_price: 4.5, supplier_name: 'Carnes del Valle S.A.' };
const status = { ...ingredient, current_stock: 9, daysUntilStockout: 2.25 };

function check(condition, text) {
  if (!condition) throw new Error(text);
}

check(producers.emitInboundOrderCreated(order, ingredient), 'A delivery must be captured.');
check(!producers.emitIngredientPriceVariance({ ...order, expected_unit_price: 4.2 }, ingredient), 'A 7% change is normal.');
check(producers.emitIngredientPriceVariance({ ...order, expected_unit_price: 4 }, ingredient), 'A 12.5% change is abnormal.');
check(producers.emitOutboundOrderCreated({ ...order, quantity: 2.5, reason: 'consumption' }, ingredient), 'Consumption must be captured.');
check(!producers.emitOutboundOrderCreated({ ...order, reason: 'waste' }, ingredient), 'Waste is not consumption.');
check(producers.emitStockWasteRegistered({ ...order, waste_reason: 'theft_suspected' }, ingredient), 'Waste must be captured.');
check(producers.emitStockThresholdTriggered(order, status), 'Crossing the minimum must be captured.');
check(!producers.emitStockThresholdTriggered(order, { ...status, current_stock: -5 }), 'It was already below the minimum.');
check(producers.emitDirectStockEditRejected(1, ingredient, 5, 'no_order_reference'), 'A rejected edit must be captured.');

const events = await telemetry.flushTelemetryQueue(async () => ({ ok: true }));
check(events.length === 6, `Expected 6 telemetry events, captured ${events.length}.`);
for (const { event_type: type, properties } of events) {
  check(
    properties.locationId === 'COL-01' && properties.country === 'CO' && properties.currency === 'COP'
      && properties.productCategory === 'protein' && properties.productId === 'BRS-BEEF-001'
      && properties.unit === 'kg' && Number.isFinite(properties.quantity),
    `${type} lacks a dimension of the briefing.`,
  );
}

console.log(JSON.stringify(events, null, 2));
