/**
 * @fileoverview Order processing module.
 *
 * Provides utilities to process, retrieve, and cancel customer orders.
 * Supports "online" and "in-store" order types. Online orders may include
 * a promotional discount code. Both order types receive a flat loyalty
 * deduction when the order total exceeds a configured threshold.
 *
 * All orders are stored in an in-memory Map keyed by their auto-assigned
 * numeric id. This store is reset whenever the module is re-evaluated.
 *
 * @module order-processor
 */

'use strict';

// ─── Constants ───────────────────────────────────────────────────────────────

/** Minimum order total (after discounts) that qualifies for the loyalty deduction. */
const LOYALTY_THRESHOLD = 100;

/** Flat amount deducted from qualifying orders as a loyalty benefit. */
const LOYALTY_DEDUCTION = 10;

/**
 * Map of promotional discount codes to their corresponding price multipliers.
 * A multiplier of 0.9 means 10 % off, 0.8 means 20 % off, etc.
 *
 * @type {Map<string, number>}
 */
const DISCOUNT_RATES = new Map([
  ['SAVE10', 0.9],  // 10 % discount
  ['SAVE20', 0.8],  // 20 % discount
  ['SAVE30', 0.7],  // 30 % discount
]);

/** Valid order type identifiers. */
const ORDER_TYPE = Object.freeze({
  ONLINE:   'online',
  IN_STORE: 'in-store',
});

/** Order status labels. */
const ORDER_STATUS = Object.freeze({
  PENDING:   'pending',
  COMPLETED: 'completed',
  CANCELLED: 'cancelled',
});

// ─── Type Definitions (JSDoc) ─────────────────────────────────────────────────

/**
 * A single line item within an order.
 *
 * @typedef {Object} OrderItem
 * @property {number} price    - Unit price of the item (must be a finite number ≥ 0).
 * @property {number} quantity - Number of units ordered (must be a finite number ≥ 0).
 */

/**
 * Raw order input supplied by a caller.
 *
 * @typedef {Object} RawOrder
 * @property {string}      type  - Order channel: `"online"` or `"in-store"`.
 * @property {OrderItem[]} items - Non-empty array of line items.
 * @property {string}      [code] - Optional promotional discount code (online orders only).
 */

/**
 * A persisted order record as stored in the in-memory store.
 *
 * @typedef {Object} SavedOrder
 * @property {number} id     - Auto-assigned unique identifier (1-based).
 * @property {number} total  - Final calculated order total in dollars.
 * @property {string} type   - Order channel (`"online"` or `"in-store"`).
 * @property {string} status - Lifecycle status of the order.
 */

// ─── In-Memory Order Store ────────────────────────────────────────────────────

/**
 * In-memory store of all processed orders, keyed by order id.
 * Using a Map provides O(1) lookups compared to the previous linear array scan.
 *
 * @type {Map<number, SavedOrder>}
 */
const orderStore = new Map();

// ─── Private Helpers ──────────────────────────────────────────────────────────

/**
 * Emits a notification message. Currently delegates to `console.log`.
 * Centralised here so the notification mechanism can be replaced without
 * touching business logic (Dependency Inversion Principle).
 *
 * @param {string} message - Human-readable notification text.
 * @returns {void}
 */
function notify(message) {
  console.log(message);
}

/**
 * Calculates the subtotal for a list of line items by summing each item's
 * `price × quantity` product.
 *
 * @param {OrderItem[]} items - Array of line items to sum.
 * @returns {number} The computed subtotal in dollars.
 * @throws {TypeError} If `items` is not an array.
 * @throws {TypeError} If any item has a non-finite `price` or `quantity`.
 */
function calculateSubtotal(items) {
  if (!Array.isArray(items)) {
    throw new TypeError('Order items must be an array.');
  }

  let subtotal = 0;

  for (const item of items) {
    if (typeof item.price !== 'number' || !Number.isFinite(item.price)) {
      throw new TypeError(
        `Item price must be a finite number; received: ${item.price}`
      );
    }
    if (typeof item.quantity !== 'number' || !Number.isFinite(item.quantity)) {
      throw new TypeError(
        `Item quantity must be a finite number; received: ${item.quantity}`
      );
    }
    subtotal += item.price * item.quantity;
  }

  return subtotal;
}

/**
 * Applies a promotional discount code to a subtotal.
 * If the code is unrecognised the subtotal is returned unchanged, preserving
 * the original module's behaviour of silently ignoring unknown codes.
 *
 * @param {number} subtotal - The pre-discount order subtotal.
 * @param {string|undefined} code - The promotional code to apply (may be absent).
 * @returns {number} The subtotal after the discount multiplier has been applied.
 */
function applyDiscountCode(subtotal, code) {
  if (!code) {
    return subtotal;
  }

  const multiplier = DISCOUNT_RATES.get(code);

  // Unknown codes are ignored — matches original behaviour.
  if (multiplier === undefined) {
    return subtotal;
  }

  return subtotal * multiplier;
}

/**
 * Applies a flat loyalty deduction to an order total when the total exceeds
 * the configured threshold.
 *
 * @param {number} amount - The order total before the loyalty deduction.
 * @returns {number} The order total after the loyalty deduction (if applicable).
 */
function applyLoyaltyDeduction(amount) {
  return amount > LOYALTY_THRESHOLD ? amount - LOYALTY_DEDUCTION : amount;
}

/**
 * Generates the next sequential order id based on the current store size.
 *
 * @returns {number} A 1-based numeric id for the next order.
 */
function nextOrderId() {
  return orderStore.size + 1;
}

/**
 * Persists a constructed order record to the in-memory store.
 *
 * @param {SavedOrder} savedOrder - The fully constructed order record to store.
 * @returns {SavedOrder} The same order record, for convenience.
 */
function persistOrder(savedOrder) {
  orderStore.set(savedOrder.id, savedOrder);
  return savedOrder;
}

// ─── Order-Type Handlers ──────────────────────────────────────────────────────

/**
 * Processes an online order: calculates the subtotal, applies any discount
 * code, applies the loyalty deduction, persists the order with `"pending"`
 * status, and emits an email-style notification.
 *
 * @param {RawOrder} order - The raw online order to process.
 * @returns {SavedOrder} The persisted online order record.
 * @throws {TypeError} If `order.items` is invalid or contains invalid items.
 */
function processOnlineOrder(order) {
  const subtotal       = calculateSubtotal(order.items);
  const discounted     = applyDiscountCode(subtotal, order.code);
  const finalTotal     = applyLoyaltyDeduction(discounted);

  const savedOrder = persistOrder({
    id:     nextOrderId(),
    total:  finalTotal,
    type:   ORDER_TYPE.ONLINE,
    status: ORDER_STATUS.PENDING,
  });

  notify(
    `Email: Your order #${savedOrder.id} total is $${savedOrder.total}`
  );

  return savedOrder;
}

/**
 * Processes an in-store order: calculates the subtotal, applies the loyalty
 * deduction, persists the order with `"completed"` status, and emits a
 * receipt-style notification.
 *
 * In-store orders do not support promotional discount codes.
 *
 * @param {RawOrder} order - The raw in-store order to process.
 * @returns {SavedOrder} The persisted in-store order record.
 * @throws {TypeError} If `order.items` is invalid or contains invalid items.
 */
function processInStoreOrder(order) {
  const subtotal   = calculateSubtotal(order.items);
  const finalTotal = applyLoyaltyDeduction(subtotal);

  const savedOrder = persistOrder({
    id:     nextOrderId(),
    total:  finalTotal,
    type:   ORDER_TYPE.IN_STORE,
    status: ORDER_STATUS.COMPLETED,
  });

  notify(`Receipt printed for $${savedOrder.total}`);

  return savedOrder;
}

// ─── Public API ───────────────────────────────────────────────────────────────

/**
 * Processes a raw order by routing it to the appropriate handler based on
 * `order.type`, then returns the persisted order record.
 *
 * Replaces the original `process` function. The name `processOrder` is used
 * to avoid shadowing Node.js's built-in `process` global.
 *
 * @param {RawOrder} order - The raw order object to process.
 * @returns {SavedOrder} The persisted order record produced by the handler.
 * @throws {TypeError}  If `order` is not a non-null object.
 * @throws {TypeError}  If `order.items` is not an array or contains invalid items.
 * @throws {RangeError} If `order.type` is not a recognised order type.
 *
 * @example
 * const saved = processOrder({
 *   type: 'online',
 *   items: [{ price: 50, quantity: 2 }],
 *   code: 'SAVE10',
 * });
 * console.log(saved.total); // 80 (100 * 0.9 - 10)
 */
function processOrder(order) {
  if (order === null || typeof order !== 'object') {
    throw new TypeError('processOrder: `order` must be a non-null object.');
  }

  switch (order.type) {
    case ORDER_TYPE.ONLINE:
      return processOnlineOrder(order);

    case ORDER_TYPE.IN_STORE:
      return processInStoreOrder(order);

    default:
      throw new RangeError(
        `processOrder: unrecognised order type "${order.type}". ` +
        `Valid types are: ${Object.values(ORDER_TYPE).join(', ')}.`
      );
  }
}

/**
 * Retrieves a saved order by its numeric id.
 *
 * @param {number} id - The unique order id to look up.
 * @returns {SavedOrder|undefined} The matching order record, or `undefined`
 *   if no order with the given id exists.
 *
 * @example
 * const order = getOrder(1);
 * if (order) {
 *   console.log(order.status);
 * }
 */
function getOrder(id) {
  return orderStore.get(id);
}

/**
 * Cancels an order by setting its status to `"cancelled"` and emitting a
 * cancellation notification.
 *
 * Replaces the original `cancel` function. Returns a boolean so callers can
 * distinguish between a successful cancellation and a not-found id.
 *
 * @param {number} id - The unique id of the order to cancel.
 * @returns {boolean} `true` if the order was found and cancelled;
 *   `false` if no order with the given id exists.
 *
 * @example
 * const success = cancelOrder(1);
 * if (!success) {
 *   console.warn('Order not found.');
 * }
 */
function cancelOrder(id) {
  const order = orderStore.get(id);

  if (order === undefined) {
    return false;
  }

  order.status = ORDER_STATUS.CANCELLED;
  notify(`Email: Order #${id} cancelled`);

  return true;
}

// ─── Exports ──────────────────────────────────────────────────────────────────

module.exports = {
  processOrder,
  getOrder,
  cancelOrder,
  // Expose constants so consumers can reference valid types/statuses
  // without relying on magic strings.
  ORDER_TYPE,
  ORDER_STATUS,
  DISCOUNT_RATES,
};