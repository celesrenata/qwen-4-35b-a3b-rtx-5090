package lru

import "container/list"

type entry[K comparable, V any] struct {
	key K
	val V
}

// Cache is a least-recently-used cache with a fixed number of entries.
type Cache[K comparable, V any] struct {
	cap   int
	order *list.List
	items map[K]*list.Element
}

func New[K comparable, V any](cap int) *Cache[K, V] {
	return &Cache[K, V]{cap: cap, order: list.New(), items: make(map[K]*list.Element, cap)}
}

func (c *Cache[K, V]) Get(k K) (V, bool) {
	if el, ok := c.items[k]; ok {
		c.order.MoveToFront(el)
		return el.Value.(*entry[K, V]).val, true
	}
	var zero V
	return zero, false
}

func (c *Cache[K, V]) Put(k K, v V) {
	if el, ok := c.items[k]; ok {
		el.Value.(*entry[K, V]).val = v
		c.order.MoveToFront(el)
		return
	}
	c.items[k] = c.order.PushFront(&entry[K, V]{k, v})
	if c.order.Len() > c.cap {
		last := c.order.Back()
		c.order.Remove(last)
		delete(c.items, last.Value.(*entry[K, V]).key)
	}
}
