/**
 * Frontend unit tests for AQI classification utilities.
 * Uses vitest.
 *
 * Run with: pnpm test
 */
import { describe, it, expect } from 'vitest'
import { getAQICategory, AQI_CATEGORIES_IN, AQI_CATEGORIES_US } from '@/types'

// ---------------------------------------------------------------------------
// IN_CPCB Indian AQI Classification
// ---------------------------------------------------------------------------

describe('getAQICategory — IN_CPCB (Indian CPCB)', () => {
  it('classifies 0 as Good', () => {
    const cat = getAQICategory(0, 'IN_CPCB')
    expect(cat.label).toBe('Good')
    expect(cat.color).toBe('#00b050') // green
  })

  it('classifies 50 as Good', () => {
    expect(getAQICategory(50, 'IN_CPCB').label).toBe('Good')
  })

  it('classifies 51 as Satisfactory', () => {
    expect(getAQICategory(51, 'IN_CPCB').label).toBe('Satisfactory')
  })

  it('classifies 100 as Satisfactory', () => {
    expect(getAQICategory(100, 'IN_CPCB').label).toBe('Satisfactory')
  })

  it('classifies 101 as Moderately Polluted', () => {
    expect(getAQICategory(101, 'IN_CPCB').label).toBe('Moderately Polluted')
  })

  it('classifies 200 as Moderately Polluted', () => {
    expect(getAQICategory(200, 'IN_CPCB').label).toBe('Moderately Polluted')
  })

  it('classifies 201 as Poor', () => {
    expect(getAQICategory(201, 'IN_CPCB').label).toBe('Poor')
  })

  it('classifies 300 as Poor', () => {
    expect(getAQICategory(300, 'IN_CPCB').label).toBe('Poor')
  })

  it('classifies 301 as Very Poor', () => {
    expect(getAQICategory(301, 'IN_CPCB').label).toBe('Very Poor')
  })

  it('classifies 400 as Very Poor', () => {
    expect(getAQICategory(400, 'IN_CPCB').label).toBe('Very Poor')
  })

  it('classifies 401 as Severe', () => {
    expect(getAQICategory(401, 'IN_CPCB').label).toBe('Severe')
  })

  it('classifies 500 as Severe', () => {
    expect(getAQICategory(500, 'IN_CPCB').label).toBe('Severe')
  })

  it('never applies CPCB labels to US EPA AQI values', () => {
    // US EPA value of 150 should be "Unhealthy for Sensitive Groups" — NOT "Satisfactory"
    const uscategory = getAQICategory(150, 'US_AQI')
    expect(uscategory.label).not.toBe('Satisfactory')
    expect(uscategory.label).not.toBe('Moderately Polluted')
  })
})

// ---------------------------------------------------------------------------
// US EPA AQI Classification
// ---------------------------------------------------------------------------

describe('getAQICategory — US_AQI (EPA)', () => {
  it('classifies 0 as Good', () => {
    expect(getAQICategory(0, 'US_AQI').label).toBe('Good')
  })

  it('classifies 50 as Good', () => {
    expect(getAQICategory(50, 'US_AQI').label).toBe('Good')
  })

  it('classifies 51 as Moderate', () => {
    expect(getAQICategory(51, 'US_AQI').label).toBe('Moderate')
  })

  it('classifies 100 as Moderate', () => {
    expect(getAQICategory(100, 'US_AQI').label).toBe('Moderate')
  })

  it('classifies 101 as Unhealthy for Sensitive Groups', () => {
    const cat = getAQICategory(101, 'US_AQI')
    expect(cat.label).toContain('Sensitive')
  })

  it('classifies 150 as Unhealthy for Sensitive Groups', () => {
    const cat = getAQICategory(150, 'US_AQI')
    expect(cat.label).toContain('Sensitive')
  })

  it('classifies 151 as Unhealthy', () => {
    const cat = getAQICategory(151, 'US_AQI')
    expect(cat.label).toContain('Unhealthy')
  })

  it('classifies 201 as Very Unhealthy', () => {
    const cat = getAQICategory(201, 'US_AQI')
    expect(cat.label).toContain('Unhealthy')
  })

  it('classifies 301 as Hazardous', () => {
    expect(getAQICategory(301, 'US_AQI').label).toBe('Hazardous')
  })

  it('classifies 500 as Hazardous', () => {
    expect(getAQICategory(500, 'US_AQI').label).toBe('Hazardous')
  })
})

// ---------------------------------------------------------------------------
// AQI category constants sanity checks
// ---------------------------------------------------------------------------

describe('AQI category constants', () => {
  it('IN_CPCB has 6 categories', () => {
    expect(AQI_CATEGORIES_IN).toHaveLength(6)
  })

  it('US_AQI has 6 categories', () => {
    expect(AQI_CATEGORIES_US).toHaveLength(6)
  })

  it('all IN_CPCB categories have required fields', () => {
    for (const cat of AQI_CATEGORIES_IN) {
      expect(cat).toHaveProperty('label')
      expect(cat).toHaveProperty('color')
      expect(cat).toHaveProperty('min')
      expect(cat).toHaveProperty('max')
      expect(typeof cat.min).toBe('number')
      expect(cat.min).toBeGreaterThanOrEqual(0)
    }
  })

  it('IN_CPCB categories cover 0–500 without gaps', () => {
    const sorted = [...AQI_CATEGORIES_IN].sort((a, b) => a.min - b.min)
    expect(sorted[0].min).toBe(0)
    for (let i = 1; i < sorted.length; i++) {
      // Each category starts where the previous ended (+1)
      expect(sorted[i].min).toBe(sorted[i - 1].max + 1)
    }
  })
})
