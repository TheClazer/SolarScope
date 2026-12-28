<script lang="ts">
  import { Tween } from 'svelte/motion'
  import { cubicOut } from 'svelte/easing'
  let { v, show = (x: number) => Math.round(x).toLocaleString('en-IN') }: { v: number; show?: (x: number) => string } = $props()
  const t = new Tween(0, { duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 650, easing: cubicOut })
  $effect(() => { t.target = v })
</script>{show(t.current)}
