import '@fontsource/dm-sans/latin-400.css';
import '@fontsource/dm-sans/latin-500.css';
import '@fontsource/dm-sans/latin-600.css';
import '@fontsource/space-grotesk/latin-600.css';
import { requireSession } from './auth.js';
import { listIngredients, getIngredient, listOrders, registerOrder, rejectDirectStockEdit } from './inventory-api.js';
import { getLocationDimensions, track } from './services/telemetry.js';
import { createIcons, Flame, MapPin, Package, ArrowDownToLine, ArrowUpFromLine, History, RefreshCw, Check, Pencil } from 'lucide';

const icons = { Flame, MapPin, Package, ArrowDownToLine, ArrowUpFromLine, History, RefreshCw, Check, Pencil };
const root = '/backoffice/inventory';
const routes = [
  ['products', 'Ingredients', 'package'],
  ['orders/inbound', 'Receive delivery', 'arrow-down-to-line'],
  ['orders/outbound', 'Log consumption / exit', 'arrow-up-from-line'],
  ['orders', 'Order history', 'history'],
];
const view = location.pathname.replace(`${root}/`, '').replace(/\/$/, '');
const active = routes.find(([route]) => route === view) ?? routes[0];
const categories = {
  carne: 'Meat', verduras_y_hortalizas: 'Vegetables', salsas_y_condimentos: 'Sauces & condiments',
  bebidas: 'Beverages', packaging: 'Packaging', productos_limpieza: 'Cleaning products',
  lacteos: 'Dairy', carbon_y_combustible: 'Charcoal & fuel',
};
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
  const parameters = new URLSearchParams(location.search);
  const locations = [
    ...Array.from({ length: 10 }, (_, index) => `COL-${String(index + 1).padStart(2, '0')}`),
    ...Array.from({ length: 4 }, (_, index) => `FLA-${String(index + 1).padStart(2, '0')}`),
  ];
  for (const identifier of locations) {
    const option = node('option', `${identifier} / ${identifier.startsWith('COL') ? 'Colombia' : 'Florida'}`);
    option.value = identifier;
    locationSelect.append(option);
  }
  if (locations.includes(parameters.get('location_id'))) locationSelect.value = parameters.get('location_id');
  element('location-field').hidden = isHistory;
  element('inventory-table').hidden = isForm;
  element('order-form').hidden = !isForm;
  element('stock-status').hidden = !outbound;
  const form = element('order-form');
  const ingredientSelect = element('ingredient');
  const quantity = element('quantity');
  const unitPrice = element('unit-price');
  const supplierId = element('supplier-id');
  const wasteReason = element('waste-reason');
  const submit = element('submit-order');
  element('submit-label').textContent = outbound ? 'Record consumption / exit' : 'Register delivery';
  element('unit-price-field').hidden = false;
  element('supplier-field').hidden = outbound;
  unitPrice.disabled = !outbound || !wasteReason.value;
  unitPrice.required = outbound && Boolean(wasteReason.value);
  supplierId.disabled = outbound;
  supplierId.required = false;
  element('waste-reason-field').hidden = !outbound;
  wasteReason.disabled = !outbound;
  wasteReason.required = false;
  wasteReason.required = false;
  wasteReason.addEventListener('change', () => {
    unitPrice.disabled = !outbound || !wasteReason.value;
    unitPrice.required = outbound && Boolean(wasteReason.value);
  });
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
    submit.disabled = saving || !ingredientSelect.value || quantity.disabled || exceeds;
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
      const ingredient = await getIngredient(ingredientSelect.value, locationSelect.value);
      if (version !== stockVersion) return;
      track('product_stock_query', {
        productId: ingredient.sku,
        locationId: locationSelect.value,
      });
      available = ingredient.current_stock;
      stockUnit = ingredient.unit;
      element('stock-status').textContent = `Available at ${locationSelect.value}: ${available} ${stockUnit}`;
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
      ? ['Ingredient', 'SKU', 'Category', 'Unit', 'Current stock', 'Stock level', 'Orders']
      : ['Ingredient', 'SKU', 'Location', 'Quantity', 'Unit price', 'Order type / reason', 'Created', 'Created by (user UUID)'];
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
        const minimumStock = Number(record.minimum_stock ?? 10);
        const level = record.current_stock <= 0 ? 'Out of stock' : record.current_stock < minimumStock ? 'Low stock' : 'Healthy';
        const levelClass = record.current_stock <= 0 ? 'empty' : record.current_stock < minimumStock ? 'low' : 'healthy';
        const badgeCell = node('td');
        badgeCell.append(node('span', level, `inventory-badge ${levelClass}`));
        const actions = node('td');
        const links = node('div', undefined, 'row-actions');
        for (const [direction, label, icon] of [
          ['inbound', 'Receive delivery', 'arrow-down-to-line'],
          ['outbound', 'Log consumption / exit', 'arrow-up-from-line'],
        ]) {
          const link = node('a', undefined, 'button secondary icon-button');
          link.title = `${label}: ${record.name}`;
          link.setAttribute('aria-label', link.title);
          link.href = `${root}/orders/${direction}?${new URLSearchParams({ ingredient_id: record.id, location_id: locationSelect.value })}`;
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
          const response = window.prompt(`Enter attempted quantity change for ${record.name} (+ or - integer):`, '0');
          const attemptedChange = Number(response);
          const dimensions = getLocationDimensions(locationSelect.value, record.category);
          if (!dimensions) return;
          if (response === null || !Number.isInteger(attemptedChange)) {
            track('direct_stock_edit_rejected', {
              locationId: locationSelect.value,
              productId: record.sku,
              attemptedQuantityChange: 0,
              rejectionReason: 'invalid_quantity',
              timestamp: new Date().toISOString(),
              ...dimensions,
            });
            return;
          }
          try {
            await rejectDirectStockEdit(record.id, {
              location_id: locationSelect.value,
              attempted_quantity_change: attemptedChange,
            });
          } catch (error) {
            if (error.status === 403) {
              track('direct_stock_edit_rejected', {
                locationId: locationSelect.value,
                productId: record.sku,
                attemptedQuantityChange: attemptedChange,
                rejectionReason: 'no_order_reference',
                timestamp: new Date().toISOString(),
                ...dimensions,
              });
            }
          }
        });
        links.append(directEdit);
        actions.append(links);
        row.append(node('td', record.name), node('td', record.sku), node('td', categories[record.category] ?? record.category),
          node('td', record.unit), node('td', record.current_stock), badgeCell, actions);
      } else {
        const timestamp = node('time', new Date(record.created_at).toLocaleString());
        timestamp.dateTime = record.created_at;
        const dateCell = node('td');
        dateCell.append(timestamp);
        const orderType = node('td');
        orderType.append(node('span', `${record.order_type === 'inbound' ? 'Inbound / delivery' : 'Outbound / consumption'}${record.waste_reason ? ` / Waste: ${record.waste_reason}` : ''}`,
          `inventory-badge ${record.order_type === 'inbound' ? 'healthy' : 'exit'}`));
        row.append(node('td', record.ingredient_name), node('td', record.ingredient_sku), node('td', record.location_id),
          node('td', record.quantity), node('td', record.unit_price ?? '—'), orderType, dateCell, node('td', record.user_uuid, 'user-uuid'));
      }
      rows.append(row);
    }
    element('table-caption').textContent = isProducts ? `Ingredient stock at ${locationSelect.value}` : 'Ingredient entries and exits across all locations';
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
      const records = await (isHistory ? listOrders() : listIngredients(locationSelect.value));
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
  locationSelect.addEventListener('change', () => { message('confirmation'); load(); });
  element('refresh').addEventListener('click', load);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (submit.disabled) return;
    if (!form.reportValidity()) {
      if (quantity.value && Number(quantity.value) <= 0) {
        track('stock_validation_failed', {
          errorType: 'negative_quantity',
          productId: ingredientSkus.get(ingredientSelect.value) ?? null,
          locationId: locationSelect.value,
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
        ingredient_id: Number(ingredientSelect.value), location_id: locationSelect.value, quantity: quantity.value,
        ...(outbound
          ? { waste_reason: wasteReason.value || null, unit_price: unitPrice.value || null }
          : { unit_price: unitPrice.value || null, supplier_id: supplierId.value.trim() }),
      });
      const ingredient = ingredientsById.get(String(order.ingredient_id));
      const dimensions = ingredient && getLocationDimensions(order.location_id, ingredient.category);
      if (dimensions && !outbound && order.supplier_id && Number.isFinite(order.quantity) && Number.isFinite(order.unit_price)) {
        track('inbound_order_created', {
          orderId: String(order.id), supplierId: order.supplier_id, productCount: 1,
          totalQuantity: order.quantity, totalCost: order.quantity * order.unit_price,
          ...dimensions,
        });
      }
      if (dimensions && !outbound && Number.isFinite(order.expected_unit_price) && Number.isFinite(order.unit_price)) {
        track('ingredient_price_variance_detected', {
          productId: ingredient.sku, expectedPrice: order.expected_unit_price,
          actualPrice: order.unit_price, variance: order.unit_price - order.expected_unit_price,
          ...dimensions,
        });
      }
      if (dimensions && outbound && order.waste_reason && Number.isFinite(order.unit_price)) {
        track('stock_waste_registered', {
          productId: ingredient.sku, quantity: order.quantity,
          cost: order.quantity * order.unit_price, reason: order.waste_reason,
          ...dimensions,
        });
      }
      if (dimensions && outbound && previousStock !== null && Number.isFinite(order.quantity)) {
        const minimumStock = Number(ingredient.minimum_stock ?? 10);
        const remainingStock = previousStock - order.quantity;
        if (previousStock >= minimumStock && remainingStock < minimumStock) {
          const status = await getIngredient(order.ingredient_id, order.location_id).catch(() => null);
          if (status && Number.isFinite(status.daysUntilStockout)) {
            track('stock_threshold_triggered', {
              productId: ingredient.sku,
              currentStock: remainingStock,
              minimumThreshold: minimumStock,
              daysUntilStockout: status.daysUntilStockout,
              ...dimensions,
            });
          }
        }
      }
      if (outbound && Number.isFinite(order.quantity)) {
        track('outbound_order_created', {
          orderId: String(order.id),
          requestingLocationId: order.location_id,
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
      unitPrice.disabled = !outbound;
      unitPrice.required = false;
      wasteReason.disabled = !outbound;
      supplierId.disabled = outbound;
      element('supplier-field').hidden = outbound;
      message('confirmation', outbound ? 'Consumption / exit recorded successfully.' : 'Delivery registered successfully.');
      await refreshStock();
    } catch (error) {
      if (outbound && error.status === 400) {
        track('stock_validation_failed', {
          errorType: 'insufficient_stock',
          productId: ingredientSkus.get(ingredientSelect.value) ?? null,
          locationId: locationSelect.value,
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
      unitPrice.disabled = !outbound || !wasteReason.value;
      unitPrice.required = outbound && Boolean(wasteReason.value);
      wasteReason.disabled = !outbound;
      element('refresh').disabled = false;
      updateQuantity();
    }
  });
  drawIcons();
  await load();
}