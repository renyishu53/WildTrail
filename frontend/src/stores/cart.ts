import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { OrderItem } from '../types'
import { getToken } from '../utils'
import {
  addToCart,
  clearCart,
  createOrder,
  getCart,
  removeCartItem,
  updateCartItem,
} from '../api/modules/orders'

export const useCartStore = defineStore('cart', () => {
  const items = ref<OrderItem[]>([])
  const loading = ref<boolean>(false)

  const total = computed<number>(() => {
    return items.value.reduce((sum: number, item: OrderItem) => {
      return sum + (item.price || 0) * (item.quantity || 0)
    }, 0)
  })

  const totalCount = computed<number>(() => {
    return items.value.reduce((sum: number, item: OrderItem) => sum + (item.quantity || 0), 0)
  })

  async function fetchCart(): Promise<void> {
    if (!getToken()) {
      items.value = []
      return
    }

    loading.value = true
    try {
      const res = await getCart()
      items.value = (res.data?.data as OrderItem[]) || []
    } catch {
      items.value = []
    } finally {
      loading.value = false
    }
  }

  async function addToCartAction(data: { product_id: number; quantity: number }): Promise<void> {
    await addToCart(data)
    await fetchCart()
  }

  async function updateQuantity(productId: number | string, quantity: number): Promise<void> {
    await updateCartItem(productId, quantity)
    const item = items.value.find((i: OrderItem) => (i.product_id || i.id) === productId)
    if (item) {
      if (quantity <= 0) {
        items.value = items.value.filter((i: OrderItem) => (i.product_id || i.id) !== productId)
      } else {
        item.quantity = quantity
      }
    }
  }

  async function removeItem(productId: number | string): Promise<void> {
    await removeCartItem(productId)
    items.value = items.value.filter((i: OrderItem) => (i.product_id || i.id) !== productId)
  }

  async function clearAll(): Promise<void> {
    await clearCart()
    items.value = []
  }

  async function checkout(productIds?: Array<number | string>) {
    const res = await createOrder(productIds)
    await fetchCart()
    return res.data.data
  }

  return {
    items,
    loading,
    total,
    totalCount,
    fetchCart,
    addToCart: addToCartAction,
    updateQuantity,
    removeItem,
    clearAll,
    checkout,
  }
})
