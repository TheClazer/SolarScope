<!-- A forest drawn as a solar module: one cell per tree, lit when that tree votes "panel". -->
<script lang="ts">
  let { trees, cols = 10, mark = -1 }: { trees: number[]; cols?: number; mark?: number } = $props()
  const lit = $derived(trees.filter(t => t >= .5).length)
</script>
<div style:--c={cols} style:--g={cols > 12 ? '2px' : '3px'} role="img" aria-label={`${lit} of ${trees.length} trees voted panel`}>
  {#each trees as t, i}<i class={{ lit: t >= .5, mark: i === mark }} style:--d={`${i * (400 / trees.length)}ms`} title={`Tree ${i + 1}: ${Math.round(t * 100)}%`}></i>{/each}
</div>
<style>
  div { display: grid; grid-template-columns: repeat(var(--c), 1fr); gap: var(--g) }
  i { aspect-ratio: 1; border-radius: 18%; background: linear-gradient(90deg, #0000 32%, #ffffff38 32% 36%, #0000 36% 64%, #ffffff38 64% 68%, #0000 68%), #24486a; animation: in .45s var(--d) var(--ease) backwards }
  .lit { background: linear-gradient(90deg, #0000 32%, #ffffff8c 32% 36%, #0000 36% 64%, #ffffff8c 64% 68%, #0000 68%), var(--sun) } .mark { box-shadow: 0 0 0 1.5px #fff, 0 0 0 3.5px var(--ink) }
  @keyframes in { from { opacity: .15; transform: scale(.55) } }
</style>
