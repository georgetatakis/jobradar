import { describe, expect, it } from 'vitest'
import { pageFor } from './nav'

describe('pageFor', () => {
  it.each([
    ['/', 'home'],
    ['/tracker', 'tracker'],
    ['/tracker/', 'tracker'],
    ['/pipeline', 'pipeline'],
    ['/pipeline/', 'pipeline'],
    ['/profiles', 'profiles'],
    ['/profiles/', 'profiles'],
    ['/nope', 'home'],
  ])('%s', (path, page) => expect(pageFor(path)).toBe(page))
})
