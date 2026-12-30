import { readFileSync } from 'node:fs';
import { test, expect } from '@playwright/test';

const schema = JSON.parse(readFileSync(new URL('../../../docs/telemetry/event-schemas.json', import.meta.url), 'utf8'));

test('telemetry events have explicit classifications and exactly six mandatory contracts', () => {
  expect(schema.events.every(event => ['mandatory', 'self_identified'].includes(event.classification)
    && event.classification === (event.mandatory ? 'mandatory' : 'self_identified'))).toBe(true);
  expect(schema.events.every(event => event.label === (event.mandatory ? 'MANDATORY' : 'SELF-IDENTIFIED'))).toBe(true);
  expect(schema.events.filter(event => event.mandatory).map(event => event.event_type).sort()).toEqual([
    'direct_stock_edit_rejected',
    'inbound_order_created',
    'ingredient_price_variance_detected',
    'outbound_order_created',
    'stock_threshold_triggered',
    'stock_waste_registered',
  ].sort());
});

test('mandatory inventory event schemas require location dimensions', () => {
  for (const name of [
    'inbound_order_created', 'outbound_order_created', 'direct_stock_edit_rejected', 'stock_threshold_triggered',
    'stock_waste_registered', 'ingredient_price_variance_detected',
  ]) {
    const event = schema.events.find(candidate => candidate.event_type === name);
    for (const dimension of ['locationId', 'country', 'currency', 'productCategory', 'productId', 'quantity', 'unit']) {
      expect(event.properties[dimension].required, `${name}.${dimension}`).toBe(true);
    }
  }
  const waste = schema.events.find(event => event.event_type === 'stock_waste_registered');
  expect(waste.properties.reason.enum).toEqual(['expired', 'kitchen_error', 'theft_suspected']);
  const threshold = schema.events.find(event => event.event_type === 'stock_threshold_triggered');
  expect(threshold.properties.currentStock.type).toBe('number');
  expect(threshold.properties.minimumThreshold.type).toBe('number');
});

test('only specified properties allow nullable exceptions', () => {
  const validation = schema.events.find(event => event.event_type === 'stock_validation_failed');
  expect(validation.properties.productId.required).toBe(false);
  expect(validation.properties.productId.nullable).toBe(true);
  const login = schema.events.find(event => event.event_type === 'user_login_successful');
  expect(login.properties.locationId.required).toBe(false);
  expect(login.properties.locationId.nullable).toBe(true);
  const nullable = schema.events.flatMap(event => Object.entries(event.properties)
    .filter(([, property]) => property.nullable).map(([name]) => `${event.event_type}.${name}`)).sort();
  expect(nullable).toEqual(['stock_validation_failed.productId', 'user_login_successful.locationId']);
});

test('threshold contract requires a configured value; UI does not invent a fixed minimum', async () => {
  const { readFileSync } = await import('node:fs');
  const { fileURLToPath } = await import('node:url');
  const inventorySource = readFileSync(fileURLToPath(new URL('../src/inventory.js', import.meta.url)), 'utf8');
  expect(inventorySource).not.toContain('minimumThreshold: 10');
  expect(inventorySource).not.toContain('available <= 10');
});

test('every contracted event is in the plan and only lists its own properties', () => {
  const plan = readFileSync(new URL('../../../docs/telemetry/telemetry-plan.md', import.meta.url), 'utf8');
  for (const event of schema.events) {
    expect(plan, event.event_type).toContain(`\`${event.event_type}\``);
    expect(event.property_allowlist).toEqual(Object.keys(event.properties));
  }
});
