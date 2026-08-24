import api from '../index'
import type { ApiResponse } from '../../types'

export interface EnvLocation {
  name: string | null
  province: string | null
  city: string | null
  district: string | null
  longitude: number | null
  latitude: number | null
  adcode: string | null
  source: string
  accuracy?: number | null
}

export interface EnvWeather {
  temperature: number
  weather: string
  wind_direction: string | null
  wind_power: string | null
  humidity: number
  precipitation_probability: number
  report_time: string | null
}

export interface EnvForecastItem {
  date: string | null
  week: string | null
  day_weather: string | null
  night_weather: string | null
  day_temp: number
  night_temp: number
  day_wind: string | null
  precipitation_probability: number
}

export interface EnvScenic {
  name: string
  status: string
  notices: string[]
  data_time: string | null
  official_channel: string | null
}

export interface EnvBundle {
  location: EnvLocation
  weather: EnvWeather | null
  forecast: EnvForecastItem[]
  advice: string[]
  scenic: EnvScenic | null
  source: string
  updated_at: string
}

export interface EnvCurrent {
  location: EnvLocation
  weather: EnvWeather | null
  advice: string[]
  source: string
  updated_at: string
}

export function getWeatherCurrent(city: string) {
  return api.get<ApiResponse<EnvCurrent>>('/weather/current', { params: { city } })
}

export function getWeatherForecast(city: string) {
  return api.get<ApiResponse<{ forecast: EnvForecastItem[]; source: string }>>('/weather/forecast', { params: { city } })
}

export function getWeatherBundle(city: string, scenic?: string) {
  return api.get<ApiResponse<EnvBundle>>('/weather/bundle', { params: scenic ? { city, scenic } : { city } })
}

export function reverseGeocode(longitude: number, latitude: number) {
  return api.get<ApiResponse<EnvLocation>>('/location/reverse-geocode', { params: { longitude, latitude } })
}

export function resolveLocation(keyword: string) {
  return api.get<ApiResponse<EnvLocation>>('/location/resolve', { params: { keyword } })
}

export function getIpLocation() {
  return api.get<ApiResponse<EnvLocation>>('/location/ip')
}
