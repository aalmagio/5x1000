<template>
  <div ref="root" class="relative">
    <div class="flex items-start justify-between gap-3 mb-3">
      <div>
        <h3 class="text-sm font-semibold text-gray-700">{{ title }}</h3>
        <p v-if="subtitle" class="text-xs text-gray-400 mt-0.5">{{ subtitle }}</p>
      </div>
      <button
        v-if="regioneSel"
        class="text-xs font-medium text-brand-600 hover:text-brand-700 whitespace-nowrap"
        @click="$emit('clear')"
      >← Tutta Italia</button>
    </div>

    <div v-if="!geo" class="animate-pulse bg-gray-50 rounded-lg" style="aspect-ratio: 884 / 1160; max-height: 520px"></div>

    <svg
      v-else
      :viewBox="viewBoxStr"
      class="w-full mx-auto block"
      style="max-height: 520px"
      role="img"
      :aria-label="title"
      @mouseleave="hover = null"
      @mousemove="onMove"
    >
      <!-- Regioni: in vista nazionale colorate e cliccabili; in zoom, sfondo neutro -->
      <g fill-rule="evenodd">
        <path
          v-for="r in geo.regioni"
          :key="r.key"
          :d="r.d"
          :fill="regioneSel ? '#f3f4f6' : fillRegione(r.key)"
          :stroke="regioneSel ? '#e5e7eb' : '#ffffff'"
          stroke-width="0.8"
          stroke-linejoin="round"
          vector-effect="non-scaling-stroke"
          class="transition-colors"
          :class="regioneSel ? 'cursor-pointer' : 'cursor-pointer hover:brightness-90'"
          @mouseenter="hover = { tipo: 'regione', key: r.key, nome: r.nome }"
          @click="onClickRegione(r.key)"
        />
      </g>

      <!-- Province della regione selezionata -->
      <g v-if="regioneSel" fill-rule="evenodd">
        <path
          v-for="p in provinceVisibili"
          :key="p.sigla"
          :d="p.d"
          :fill="fillProvincia(p.sigla)"
          :stroke="provinciaSel === p.sigla ? '#111827' : '#ffffff'"
          :stroke-width="provinciaSel === p.sigla ? 2 : 0.8"
          stroke-linejoin="round"
          vector-effect="non-scaling-stroke"
          class="cursor-pointer hover:brightness-90 transition-colors"
          @mouseenter="hover = { tipo: 'provincia', key: p.sigla, nome: p.nome + ' (' + p.sigla + ')' }"
          @click.stop="$emit('select-provincia', p.sigla)"
        />
      </g>
    </svg>

    <!-- Legenda -->
    <div v-if="geo" class="flex items-center gap-2 mt-3 text-xs text-gray-400">
      <span>{{ formatShort(legendaMin) }}</span>
      <span
        class="flex-1 h-2 rounded"
        :style="{ background: `linear-gradient(to right, ${colorLow}, ${colorHigh})` }"
      ></span>
      <span>{{ formatShort(legendaMax) }}</span>
      <span class="inline-block w-3 h-3 rounded-sm ml-2 bg-gray-200"></span>
      <span>n.d.</span>
    </div>

    <!-- Tooltip -->
    <div
      v-if="hover && tooltipTesto"
      class="pointer-events-none absolute z-20 bg-gray-900 text-white text-xs rounded-md px-2.5 py-1.5 shadow-lg whitespace-nowrap"
      :style="{ left: tip.x + 'px', top: tip.y + 'px' }"
    >
      <p class="font-semibold">{{ hover.nome }}</p>
      <p class="text-gray-300">{{ tooltipTesto }}</p>
    </div>

    <p v-if="geo" class="mt-2 text-[10px] text-gray-300">
      Confini: ISTAT (CC BY 4.0), semplificati.
    </p>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'

const props = defineProps({
  /** [{ regione: 'Lombardia', value: number, n_enti?: number }] */
  regioni:     { type: Array,  default: () => [] },
  /** [{ provincia: 'MI', value: number, n_enti?: number }] della regione selezionata */
  province:    { type: Array,  default: () => [] },
  regioneSel:  { type: String, default: null },   // nome display della regione
  provinciaSel:{ type: String, default: null },   // sigla
  title:       { type: String, default: 'Importo erogato' },
  subtitle:    { type: String, default: '' },
  colorLow:    { type: String, default: '#dbeafe' },
  colorHigh:   { type: String, default: '#1e40af' },
  formatFn:    { type: Function, default: null },
})
const emit = defineEmits(['select-regione', 'select-provincia', 'clear'])

const geo = ref(null)
const hover = ref(null)
const tip = ref({ x: 0, y: 0 })
const root = ref(null)

onMounted(async () => {
  geo.value = (await import('../data/italia_geo.json')).default
  vb.value = [...geo.value.viewBox]
})

// ── Normalizzazione nomi regione (stessa logica di genera_geo.py) ────────────
function normalize(s) {
  return (s ?? '').split('/')[0].toLowerCase()
    .normalize('NFD').replace(/[̀-ͯ]/g, '')
    .replace(/['`’]/g, '')
    .replace(/[-\s]+/g, ' ').trim()
}

const regioneByKey = computed(() => {
  const m = {}
  for (const r of props.regioni) m[normalize(r.regione)] = r
  return m
})
const provByKey = computed(() => {
  const m = {}
  for (const p of props.province) m[p.provincia] = p
  return m
})
const selKey = computed(() => (props.regioneSel ? normalize(props.regioneSel) : null))

const provinceVisibili = computed(() =>
  geo.value && selKey.value ? geo.value.province.filter(p => p.reg === selKey.value) : []
)

// ── Colori: scala radice quadrata (gli importi sono molto sbilanciati) ───────
const valoriAttivi = computed(() => {
  const src = props.regioneSel ? props.province : props.regioni
  return src.map(d => d.value).filter(v => v != null && v > 0)
})
const legendaMin = computed(() => 0)
const legendaMax = computed(() => (valoriAttivi.value.length ? Math.max(...valoriAttivi.value) : 0))

function lerp(hexA, hexB, t) {
  const p = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16))
  const [r1, g1, b1] = p(hexA), [r2, g2, b2] = p(hexB)
  return `rgb(${Math.round(r1 + (r2 - r1) * t)},${Math.round(g1 + (g2 - g1) * t)},${Math.round(b1 + (b2 - b1) * t)})`
}
function colore(v) {
  if (v == null) return '#e5e7eb'
  const max = legendaMax.value
  const t = max > 0 ? Math.sqrt(Math.max(v, 0) / max) : 0
  return lerp(props.colorLow, props.colorHigh, t)
}
const fillRegione = key => colore(regioneByKey.value[key]?.value)
const fillProvincia = sigla => colore(provByKey.value[sigla]?.value)

function formatShort(v) {
  if (props.formatFn) return props.formatFn(v)
  if (v == null) return '–'
  if (v >= 1e9) return (v / 1e9).toFixed(1) + 'Mrd'
  if (v >= 1e6) return (v / 1e6).toFixed(1) + 'M'
  if (v >= 1e3) return (v / 1e3).toFixed(0) + 'k'
  return String(v)
}

// ── Tooltip ──────────────────────────────────────────────────────────────────
const tooltipTesto = computed(() => {
  if (!hover.value) return ''
  const d = hover.value.tipo === 'regione'
    ? regioneByKey.value[hover.value.key]
    : provByKey.value[hover.value.key]
  if (!d || d.value == null) return 'dato non disponibile'
  const enti = d.n_enti != null ? ` · ${new Intl.NumberFormat('it-IT').format(d.n_enti)} enti` : ''
  return formatShort(d.value) + enti
})

function onMove(e) {
  const rect = root.value?.getBoundingClientRect()
  if (!rect) return
  tip.value = { x: e.clientX - rect.left + 14, y: e.clientY - rect.top + 14 }
}

// ── Click e zoom ─────────────────────────────────────────────────────────────
function onClickRegione(key) {
  const r = regioneByKey.value[key]
  if (r) emit('select-regione', r.regione)
}

const vb = ref([0, 0, 884, 1160])
const viewBoxStr = computed(() => vb.value.map(n => n.toFixed(1)).join(' '))

function targetVb() {
  if (!geo.value) return [0, 0, 884, 1160]
  if (!selKey.value) return [...geo.value.viewBox]
  const r = geo.value.regioni.find(x => x.key === selKey.value)
  if (!r) return [...geo.value.viewBox]
  const [x0, y0, x1, y1] = r.bbox
  const pad = Math.max(x1 - x0, y1 - y0) * 0.08
  return [x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad]
}

let raf = null
function animaVb(to) {
  if (raf) cancelAnimationFrame(raf)
  const from = [...vb.value]
  const t0 = performance.now()
  const durata = 350
  const step = now => {
    const k = Math.min(1, (now - t0) / durata)
    const e = 1 - Math.pow(1 - k, 3)
    vb.value = from.map((v, i) => v + (to[i] - v) * e)
    raf = k < 1 ? requestAnimationFrame(step) : null
  }
  raf = requestAnimationFrame(step)
}

watch([selKey, geo], () => { if (geo.value) animaVb(targetVb()) })
onBeforeUnmount(() => { if (raf) cancelAnimationFrame(raf) })
</script>
