/**
 * Simulated network latency (300–800 ms). When the real backend exists, replace
 * the body of each service with a fetch to /api/v1 and drop this helper.
 */
export function simulate<T>(produce: () => T): Promise<T> {
  const delay = 300 + Math.random() * 500
  return new Promise((resolve, reject) => {
    setTimeout(() => {
      try {
        resolve(produce())
      } catch (e) {
        reject(e)
      }
    }, delay)
  })
}

export function paginate<T>(items: T[], page = 1, pageSize = 20) {
  const start = (page - 1) * pageSize
  return { items: items.slice(start, start + pageSize), total: items.length, page, pageSize }
}
