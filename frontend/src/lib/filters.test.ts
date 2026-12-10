import { describe, expect, it } from 'vitest'
import { EMPTY_FILTERS, PAGE_SIZE, activeCount, parseFilters, toApiSearch, toUrlSearch, type Filters } from './filters'

const FULL: Filters = {
  q: 'python backend',
  seniority: ['intern', 'entry'],
  workplace: ['remote', 'hybrid'],
  status: 'saved',
  minFit: 60,
  minSalary: 50000,
  page: 3,
  job: 42,
}

describe('parseFilters', () => {
  it('empty search gives the defaults, with or without ?', () => {
    expect(parseFilters('')).toEqual(EMPTY_FILTERS)
    expect(parseFilters('?')).toEqual(EMPTY_FILTERS)
  })

  it('parses repeated seniority and workplace in canonical order', () => {
    const f = parseFilters('?seniority=mid&seniority=intern&workplace=onsite&workplace=remote')
    expect(f.seniority).toEqual(['intern', 'mid'])
    expect(f.workplace).toEqual(['remote', 'onsite'])
  })

  it('drops invalid and duplicate values', () => {
    const f = parseFilters('seniority=entry&seniority=entry&seniority=guru&workplace=moon&status=bogus')
    expect(f.seniority).toEqual(['entry'])
    expect(f.workplace).toEqual([])
    expect(f.status).toBeNull()
  })

  it.each([
    ['min_fit=101'],
    ['min_fit=-5'],
    ['min_fit=5.5'],
    ['min_fit=abc'],
    ['min_fit=0'],
    ['min_salary=-1'],
    ['min_salary=1.5'],
    ['min_salary=0'],
  ])('%s -> null', (qs) => {
    const f = parseFilters(qs)
    expect(f.minFit).toBeNull()
    expect(f.minSalary).toBeNull()
  })

  it('keeps in-range numbers', () => {
    const f = parseFilters('min_fit=100&min_salary=1')
    expect(f.minFit).toBe(100)
    expect(f.minSalary).toBe(1)
  })

  it.each([['page=0'], ['page=-2'], ['page=1.5'], ['page=x'], ['']])('bad page %j -> 1', (qs) => {
    expect(parseFilters(qs).page).toBe(1)
  })

  it('reads a valid page', () => {
    expect(parseFilters('page=4').page).toBe(4)
  })

  it('reads a valid job', () => {
    expect(parseFilters('job=7').job).toBe(7)
  })

  it.each([['job=0'], ['job=-1'], ['job=1.5'], ['job=x'], ['job=']])('bad job %j -> null', (qs) => {
    expect(parseFilters(qs).job).toBeNull()
  })

  it('trims q and cuts it to 200 chars', () => {
    expect(parseFilters('q=%20%20sql%20%20').q).toBe('sql')
    expect(parseFilters(`q=${'a'.repeat(300)}`).q).toHaveLength(200)
  })
})

describe('toUrlSearch', () => {
  it("is '' for defaults", () => {
    expect(toUrlSearch(EMPTY_FILTERS)).toBe('')
  })

  it('omits page at 1 and includes it above', () => {
    expect(toUrlSearch({ ...EMPTY_FILTERS, q: 'sql' })).toBe('?q=sql')
    expect(toUrlSearch({ ...EMPTY_FILTERS, page: 2 })).toBe('?page=2')
  })

  it('round-trips a fully populated Filters', () => {
    expect(parseFilters(toUrlSearch(FULL))).toEqual(FULL)
  })
})

describe('toApiSearch', () => {
  it('adds limit and offset', () => {
    const p = new URLSearchParams(toApiSearch(EMPTY_FILTERS))
    expect(p.get('limit')).toBe(String(PAGE_SIZE))
    expect(p.get('offset')).toBe('0')
  })

  it('page 3 has limit=25 and offset=50, with repeated seniority and snake_case names', () => {
    const s = toApiSearch(FULL)
    expect(s.startsWith('?')).toBe(true)
    const p = new URLSearchParams(s)
    expect(p.get('limit')).toBe('25')
    expect(p.get('offset')).toBe('50')
    expect(p.getAll('seniority')).toEqual(['intern', 'entry'])
    expect(p.getAll('workplace')).toEqual(['remote', 'hybrid'])
    expect(p.get('status')).toBe('saved')
    expect(p.get('min_fit')).toBe('60')
    expect(p.get('min_salary')).toBe('50000')
    expect(p.has('page')).toBe(false)
    expect(p.has('job')).toBe(false)
  })
})

describe('raw q and custom limit', () => {
  it('limit 100 on page 1 gives offset 0', () => {
    const p = new URLSearchParams(toApiSearch({ ...FULL, page: 1 }, 100))
    expect(p.get('limit')).toBe('100')
    expect(p.get('offset')).toBe('0')
  })

  it('blank q sends no q and is not active', () => {
    const f = { ...EMPTY_FILTERS, q: '  ' }
    expect(new URLSearchParams(toApiSearch(f)).has('q')).toBe(false)
    expect(activeCount(f)).toBe(0)
  })

  it('q is trimmed in the API search', () => {
    expect(new URLSearchParams(toApiSearch({ ...EMPTY_FILTERS, q: ' py ' })).get('q')).toBe('py')
  })
})

describe('activeCount', () => {
  it('is 0 for defaults and ignores page', () => {
    expect(activeCount(EMPTY_FILTERS)).toBe(0)
    expect(activeCount({ ...EMPTY_FILTERS, page: 5 })).toBe(0)
    expect(activeCount({ ...EMPTY_FILTERS, job: 9 })).toBe(0)
  })

  it('counts groups, not values', () => {
    expect(activeCount(FULL)).toBe(6)
    expect(activeCount({ ...EMPTY_FILTERS, seniority: ['entry', 'mid'] })).toBe(1)
  })
})
