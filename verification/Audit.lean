import Lean
import GpuKernelProof

open Lean Elab Command

run_cmd do
  let env ← getEnv
  let allowed : List Name := [`propext, `Quot.sound, `Classical.choice]
  let mut checked := 0
  for (name, info) in env.constants.toList do
    let some idx := env.getModuleIdxFor? name | continue
    unless (`GpuKernelProof).isPrefixOf env.header.moduleNames[idx.toNat]! do continue
    if let .axiomInfo _ := info then
      throwError "Local axiom {name}"
    unless info.isTheorem do continue
    checked := checked + 1
    for dependency in ← Lean.collectAxioms name do
      unless allowed.contains dependency do
        throwError "Unexpected axiom {dependency} in {name}"
    IO.println s!"theorem {name}"
  if checked == 0 then throwError "No theorems loaded"
  IO.println s!"total_theorems_audited {checked}"
