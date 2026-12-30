import '@fontsource/dm-sans/latin-400.css';
import '@fontsource/dm-sans/latin-500.css';
import '@fontsource/dm-sans/latin-600.css';
import '@fontsource/space-grotesk/latin-600.css';
import { requireSession } from './auth.js';
import { listIngredients, getIngredient, listOrders, listSuppliers, registerOrder, rejectDirectStockEdit } from './inventory-api.js';
import { getLocationDimensions, getTelemetryLocation, track } from './services/telemetry.js';
import {
  emitDirectStockEditRejected,
  emitIngredientPriceVariance,
  emitInboundOrderCreated,
  emitStockThresholdTriggered,
  emitStockWasteRegistered,
} from './services/inventory-telemetry.js';
import { createIcons, Flame, MapPin, Package, ArrowDownToLine, ArrowUpFromLine, History, RefreshCw, Check, Pencil } from 'lucide';

const icons = { Flame, MapPin, Package, ArrowDownToLine, ArrowUpFromLine, History, RefreshCw, Check, Pencil };
const root = '/backoffice/inventory';
const routes = [
  ['products', 'Ingredients', 'package'],
  ['orders/inbound', 'Receive delivery', 'arrow-down-to-line'],
  ['orders/outbound', 'Log consumption or waste', 'arrow-up-from-line'],
  ['orders', 'Order history', 'history'],
];
const view = location.pathname.replace(`${root}/`, '').replace(/\/$/, '');
const active = routes.find(([route]) => route === view) ?? routes[0];
const categories = {
  meat: 'Meat', produce: 'Produce', sauce: 'Sauce', beverage: 'Beverage', packaging: 'Packaging', cleaning: 'Cleaning',
};
const countries = { CO: 'Colombia', US: 'United States' };
const supplierCountries = { CO: 'Colombia', US: 'USA' };
const currencies = { CO: 'COP', US: 'USD' };
const LOCATION_COUNT = 14;
// Locations 1 to 10 are in Colombia and 11 to 14 in Florida, the order used by the rest of the platform.
const countryOf = location => (Number(location) <= 10 ? 'CO' : 'US');
const element = identifier => document.getElementById(identifier);
function node(tag, text, className) {
  const created = document.createElement(tag);
  if (text !== undefined) created.textContent = text;
  if (className) created.className = className;
  return created;
}
function message(identifier, text = '') {
  element(identifier).textContent = text;
  element(identifier).hidden = !text;
}
function drawIcons() { createIcons({ icons }); }

document.title = `${active[1]} | Brasaland Inventory`;
const tabs = element('inventory-tabs');
for (const [route, label, icon] of routes) {
  const link = node('a', undefined, 'inventory-tab');
  link.href = `${root}/${route}`;
  if (route === active[0]) link.setAttribute('aria-current', 'page');
  const image = node('i');
  image.dataset.lucide = icon;
  image.setAttribute('aria-hidden', 'true');
  link.append(image, node('span', label));
  tabs.append(link);
}
element('view-title').textContent = active[1];

if (await requireSession()) {
  const isProducts = active[0] === 'products';
  const isHistory = active[0] === 'orders';
  const outbound = active[0] === 'orders/outbound';
  const isForm = !isProducts && !isHistory;
  const locationSelect = element('location');
  const countrySelect = element('country');
  const parameters = new URLSearchParams(location.search);
  for (let number = 1; number <= LOCATION_COUNT; number += 1) {
    locationSelect.append(new Option(`Location ${number} (${countries[countryOf(number)]})`, number));
  }
  element('country-field').hidden = !isProducts;
  element('inventory-table').hidden = isForm;
  element('order-form').hidden = !isForm;
  element('stock-status').hidden = !outbound;
  const form = element('order-form');
  const ingredientSelect = element('ingredient');
  const quantity = element('quantity');
  const unitPrice = element('unit-price');
  const supplierName = element('supplier-name');
  const reason = element('reason');
  const wasteReason = element('waste-reason');
  const submit = element('submit-order');
  element('submit-label').textContent = outbound ? 'Log exit' : 'Register delivery';
  element('supplier-field').hidden = outbound;
  supplierName.disabled = outbound;
  element('reason-field').hidden = !outbound;
  reason.disabled = !outbound;

  // Deliveries may carry a price. Exits only need one when they are waste, to know what it cost.
  function updateReason() {
    const waste = outbound && reason.value === 'waste';
    element('waste-reason-field').hidden = !waste;
    wasteReason.disabled = !waste;
    element('unit-price-field').hidden = outbound && !waste;
    unitPrice.disabled = outbound && !waste;
    unitPrice.required = waste;
    const currency = locationSelect.value ? ` in ${currencies[countryOf(locationSelect.value)]}` : '';
    element('unit-price-label').textContent = `Unit price${currency}${waste ? '' : ' (optional)'}`;
  }

  let supplierIds = new Map();
  let supplierVersion = 0;
  async function loadSuppliers() {
    if (outbound || !isForm || !locationSelect.value) return;
    const version = ++supplierVersion;
    // The directory only suggests names: a delivery can be registered without it.
    const suppliers = await listSuppliers(supplierCountries[countryOf(locationSelect.value)]).catch(() => []);
    if (version !== supplierVersion) return;
    supplierIds = new Map(suppliers.map(supplier => [supplier.name, String(supplier.id)]));
    element('supplier-options').replaceChildren(...suppliers.map(supplier => new Option(supplier.name, supplier.name)));
  }

  let available = null;
  let stockUnit = '';
  let stockVersion = 0;
  let loadVersion = 0;
  let saving = false;
  let ingredientSkus = new Map();
  let ingredientsById = new Map();

  function updateQuantity() {
    const exceeds = outbound && available !== null && Number(quantity.value) > available;
    message('quantity-warning', exceeds ? `Quantity exceeds the available stock of ${available} ${stockUnit}.` : '');
    quantity.setAttribute('aria-invalid', exceeds ? 'true' : 'false');
    submit.disabled = saving || !ingredientSelect.value || quantity.disabled;
  }

  async function refreshStock() {
    const version = ++stockVersion;
    available = null;
    message('quantity-error');
    message('quantity-warning');
    quantity.disabled = outbound || !ingredientSelect.value;
    updateQuantity();
    if (!outbound || !ingredientSelect.value) {
      element('stock-status').textContent = 'Select an ingredient to see available stock.';
      return;
    }
    element('stock-status').textContent = 'Checking available stock...';
    try {
      const ingredient = await getIngredient(ingredientSelect.value);
      if (version !== stockVersion) return;
      if (locationSelect.value) {
        track('product_stock_query', {
          productId: ingredient.sku,
          locationId: getTelemetryLocation(locationSelect.value),
        });
      }
      available = ingredient.current_stock;
      stockUnit = ingredient.unit;
      element('stock-status').textContent = `Current stock: ${available} ${stockUnit}`;
      quantity.disabled = false;
      updateQuantity();
    } catch (error) {
      if (version !== stockVersion) return;
      element('stock-status').textContent = 'Available stock could not be verified.';
      message('quantity-error', error.message);
    }
  }

  function renderTable(records) {
    const head = element('table-head');
    const rows = element('table-rows');
    head.replaceChildren();
    rows.replaceChildren();
    const headings = isProducts
      ? ['Ingredient', 'SKU', 'Category', 'Country', 'Unit', 'Current stock', 'Stock level', 'Orders']
      : ['Ingredient', 'SKU', 'Quantity', 'Order type', 'Reason', 'Supplier', 'Location', 'Unit price', 'Created', 'Created by (user UUID)'];
    const headingRow = node('tr');
    for (const title of headings) {
      const heading = node('th', title);
      heading.scope = 'col';
      headingRow.append(heading);
    }
    head.append(headingRow);
    for (const record of records) {
      const row = node('tr');
      if (isProducts) {
        // Low means below the minimum configured for the ingredient, 10 by default. Zero is out of stock.
        const minimumStock = Number(record.minimum_stock ?? 10);
        const level = record.current_stock <= 0 ? 'Out of stock' : record.current_stock < minimumStock ? 'Low stock' : 'Healthy';
        const levelClass = record.current_stock <= 0 ? 'empty' : record.current_stock < minimumStock ? 'low' : 'healthy';
        const badgeCell = node('td');
        badgeCell.append(node('span', level, `inventory-badge ${levelClass}`));
        const actions = node('td');
        const links = node('div', undefined, 'row-actions');
        for (const [direction, label, icon] of [
          ['inbound', 'Receive delivery', 'arrow-down-to-line'],
          ['outbound', 'Log consumption or waste', 'arrow-up-from-line'],
        ]) {
          const link = node('a', undefined, 'button secondary icon-button');
          link.title = `${label}: ${record.name}`;
          link.setAttribute('aria-label', link.title);
          link.href = `${root}/orders/${direction}?${new URLSearchParams({ ingredient_id: record.id })}`;
          const image = node('i');
          image.dataset.lucide = icon;
          image.setAttribute('aria-hidden', 'true');
          link.append(image);
          links.append(link);
        }
        const directEdit = node('button', undefined, 'button secondary icon-button');
        directEdit.type = 'button';
        directEdit.title = `Attempt direct stock edit: ${record.name}`;
        directEdit.setAttribute('aria-label', directEdit.title);
        const directEditIcon = node('i');
        directEditIcon.dataset.lucide = 'pencil';
        directEditIcon.setAttribute('aria-hidden', 'true');
        directEdit.append(directEditIcon);
        directEdit.addEventListener('click', async () => {
          const response = window.prompt(`Stock only changes with a delivery or an exit. Change you want for ${record.name} (whole number):`, '0');
          if (response === null) return;
          const requestedLocation = Number(window.prompt(`Location (1 to ${LOCATION_COUNT}):`, record.country === 'CO' ? '1' : '11'));
          if (!getTelemetryLocation(requestedLocation)) return;
          const attemptedChange = Number(response);
          if (!Number.isInteger(attemptedChange)) {
            emitDirectStockEditRejected(requestedLocation, record, 0, 'invalid_quantity');
            message('page-error', 'Enter a whole number. The stock was not changed.');
            return;
          }
          try {
            await rejectDirectStockEdit(record.id, {
              location_id: requestedLocation,
              attempted_quantity_change: attemptedChange,
            });
          } catch (error) {
            message('page-error', error.message);
            if (error.status === 403) {
              emitDirectStockEditRejected(requestedLocation, record, attemptedChange, 'no_order_reference');
            }
          }
        });
        links.append(directEdit);
        actions.append(links);
        row.append(node('td', record.name), node('td', record.sku), node('td', categories[record.category] ?? record.category),
          node('td', countries[record.country] ?? record.country), node('td', record.unit), node('td', record.current_stock), badgeCell, actions);
      } else {
        const timestamp = node('time', new Date(record.created_at).toLocaleString());
        timestamp.dateTime = record.created_at;
        const dateCell = node('td');
        dateCell.append(timestamp);
        const orderType = node('td');
        orderType.append(node('span', record.order_type === 'inbound' ? 'Entry' : 'Exit',
          `inventory-badge ${record.order_type === 'inbound' ? 'healthy' : 'exit'}`));
        const reasonText = record.reason === 'waste'
          ? `Waste${record.waste_reason ? `: ${record.waste_reason.replaceAll('_', ' ')}` : ''}` : record.reason ? 'Consumption' : '—';
        row.append(node('td', record.ingredient_name), node('td', record.ingredient_sku),
          node('td', `${record.quantity} ${record.ingredient_unit}`), orderType, node('td', reasonText),
          node('td', record.supplier_name ?? '—'), node('td', record.location_id),
          node('td', record.unit_price === null ? '—' : `${record.unit_price} ${currencies[countryOf(record.location_id)]}`),
          dateCell, node('td', record.user_uuid, 'user-uuid'));
      }
      rows.append(row);
    }
    element('table-caption').textContent = isProducts ? 'Current stock of each ingredient' : 'Ingredient entries and exits at every location';
    message('empty-state', records.length ? '' : isProducts ? 'No ingredients have been registered.' : 'No deliveries or consumption orders have been recorded.');
    drawIcons();
  }

  async function load() {
    const version = ++loadVersion;
    ++stockVersion;
    available = null;
    quantity.disabled = true;
    submit.disabled = true;
    ingredientSelect.disabled = true;
    message('page-error');
    message('quantity-error');
    message('quantity-warning');
    message('empty-state');
    element('table-rows').replaceChildren();
    message('page-status', 'Loading ingredient inventory...');
    if (outbound) element('stock-status').textContent = 'Checking available stock...';
    try {
      const records = await (isHistory ? listOrders() : listIngredients(isProducts ? countrySelect.value : ''));
      if (version !== loadVersion) return;
      if (isForm) {
        ingredientSkus = new Map(records.map(ingredient => [String(ingredient.id), ingredient.sku]));
        ingredientsById = new Map(records.map(ingredient => [String(ingredient.id), ingredient]));
        const previous = ingredientSelect.value || parameters.get('ingredient_id');
        ingredientSelect.replaceChildren(new Option('Select an ingredient', ''));
        for (const ingredient of records) ingredientSelect.append(new Option(`${ingredient.name} / ${ingredient.unit}`, ingredient.id));
        if (records.some(ingredient => String(ingredient.id) === previous)) ingredientSelect.value = previous;
        ingredientSelect.disabled = false;
        message('empty-state', records.length ? '' : 'No ingredients have been registered.');
        await refreshStock();
      } else renderTable(records);
      if (version === loadVersion) message('page-status', isForm ? '' : `${records.length} ${isProducts ? 'ingredients' : 'orders'}`);
    } catch (error) {
      if (version !== loadVersion) return;
      message('page-status');
      message('page-error', error.message);
    }
  }

  ingredientSelect.addEventListener('change', () => {
    quantity.value = '';
    message('confirmation');
    refreshStock();
  });
  quantity.addEventListener('input', () => { message('quantity-error'); updateQuantity(); });
  countrySelect.addEventListener('change', load);
  locationSelect.addEventListener('change', () => { message('confirmation'); updateReason(); loadSuppliers(); });
  reason.addEventListener('change', updateReason);
  element('refresh').addEventListener('click', load);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (submit.disabled) return;
    if (!form.reportValidity()) {
      if (quantity.value && Number(quantity.value) <= 0) {
        track('stock_validation_failed', {
          errorType: 'negative_quantity',
          productId: ingredientSkus.get(ingredientSelect.value) ?? null,
          locationId: getTelemetryLocation(locationSelect.value),
          attemptedValue: quantity.value.slice(0, 100),
        });
      }
      return;
    }
    saving = true;
    updateQuantity();
    ingredientSelect.disabled = true;
    locationSelect.disabled = true;
    quantity.disabled = true;
    element('refresh').disabled = true;
    message('confirmation');
    message('page-error');
    message('quantity-error');
    try {
      const previousStock = outbound ? available : null;
      const order = await registerOrder(outbound ? 'outbound' : 'inbound', {
        ingredient_id: Number(ingredientSelect.value),
        location_id: Number(locationSelect.value),
        quantity: quantity.value,
        unit_price: unitPrice.disabled ? null : unitPrice.value || null,
        ...(outbound
          ? { reason: reason.value, waste_reason: wasteReason.disabled ? null : wasteReason.value }
          : { supplier_name: supplierName.value.trim(), supplier_id: supplierIds.get(supplierName.value.trim()) ?? null }),
      });
      const ingredient = ingredientsById.get(String(order.ingredient_id));
      const dimensions = ingredient && getLocationDimensions(order.location_id, ingredient.category);
      if (!outbound) emitInboundOrderCreated(order, ingredient);
      if (!outbound) emitIngredientPriceVariance(order, ingredient);
      if (outbound) emitStockWasteRegistered(order, ingredient);
      if (dimensions && outbound && previousStock !== null && Number.isFinite(order.quantity)) {
        const minimumStock = Number(ingredient.minimum_stock ?? 10);
        const remainingStock = previousStock - order.quantity;
        if (previousStock >= minimumStock && remainingStock < minimumStock) {
          const status = await getIngredient(order.ingredient_id).catch(() => null);
          if (status && Number.isFinite(status.daysUntilStockout)) {
            emitStockThresholdTriggered(order, ingredient, previousStock, remainingStock, status.daysUntilStockout);
          }
        }
      }
      if (outbound && Number.isFinite(order.quantity)) {
        track('outbound_order_created', {
          orderId: String(order.id),
          requestingLocationId: getTelemetryLocation(order.location_id),
          productCount: 1,
          totalQuantity: order.quantity,
          priority: 'routine',
        });
      }
      track('feature_clicked', {
        featureName: outbound ? 'record_consumption' : 'register_delivery',
        pageContext: location.pathname,
        actionResult: 'success',
      });
      form.reset();
      updateReason();
      message('confirmation', outbound ? 'Exit logged successfully.' : 'Delivery registered successfully.');
      await refreshStock();
    } catch (error) {
      if (outbound && error.status === 400) {
        track('stock_validation_failed', {
          errorType: 'insufficient_stock',
          productId: ingredientSkus.get(ingredientSelect.value) ?? null,
          locationId: getTelemetryLocation(locationSelect.value),
          attemptedValue: quantity.value.slice(0, 100),
        });
        track('feature_clicked', {
          featureName: 'record_consumption',
          pageContext: location.pathname,
          actionResult: 'error',
        });
        await refreshStock();
        message('quantity-error', error.message);
      } else {
        track('feature_clicked', {
          featureName: outbound ? 'record_consumption' : 'register_delivery',
          pageContext: location.pathname,
          actionResult: 'error',
        });
        message('page-error', error.message);
      }
    } finally {
      saving = false;
      ingredientSelect.disabled = false;
      locationSelect.disabled = false;
      quantity.disabled = !ingredientSelect.value || (outbound && available === null);
      element('refresh').disabled = false;
      updateQuantity();
    }
  });
  updateReason();
  drawIcons();
  await load();
}
