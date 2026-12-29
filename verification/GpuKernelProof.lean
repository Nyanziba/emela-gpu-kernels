/-! # Proved GPU compute kernel reference oracles (`reduce_sum`, `prefix_scan`, `sort`)

Formally proved in Lean 4 and extracted to pure Emela via `Allianaab2m/leanfran-emela`
(`#emit_emela`) into `src/lean_oracle.emel`. Cross-checked against `GpuKernels.Oracle`
in `test/lean_oracle_test.emel`. -/

namespace GpuKernelProof

/-- Non-decreasing predicate on a list of natural numbers. -/
def IsSorted : List Nat → Prop
  | [] => True
  | [_] => True
  | a :: b :: rest => a ≤ b ∧ IsSorted (b :: rest)

/-- Reference sum reduction (`reduce_sum_u32`). -/
def reduceSum : List Nat → Nat
  | [] => 0
  | x :: xs => x + reduceSum xs

/-- Helper for inclusive prefix scan with running accumulator. -/
def prefixScanGo (acc : Nat) : List Nat → List Nat
  | [] => []
  | x :: xs =>
    let s := acc + x
    s :: prefixScanGo s xs

/-- Inclusive prefix scan (`prefix_scan_u32`). -/
def prefixScan (xs : List Nat) : List Nat :=
  prefixScanGo 0 xs

theorem prefixScanGo_length (acc : Nat) (xs : List Nat) :
    (prefixScanGo acc xs).length = xs.length := by
  induction xs generalizing acc with
  | nil => rfl
  | cons x xs ih => simp [prefixScanGo, ih]

theorem prefixScan_length (xs : List Nat) : (prefixScan xs).length = xs.length :=
  prefixScanGo_length 0 xs

theorem prefixScanGo_last (acc : Nat) (x : Nat) (xs : List Nat) :
    (prefixScanGo acc (x :: xs)).getLast? = some (acc + reduceSum (x :: xs)) := by
  induction xs generalizing acc x with
  | nil => simp [prefixScanGo, reduceSum]
  | cons y ys ih =>
    have h := ih (acc + x) y
    simp only [prefixScanGo, List.getLast?_cons_cons, reduceSum, Nat.add_assoc] at h ⊢
    exact h

theorem prefixScan_last (x : Nat) (xs : List Nat) :
    (prefixScan (x :: xs)).getLast? = some (reduceSum (x :: xs)) := by
  simpa [prefixScan] using prefixScanGo_last 0 x xs

theorem prefixScanGo_sorted (acc : Nat) (xs : List Nat) :
    IsSorted (prefixScanGo acc xs) := by
  induction xs generalizing acc with
  | nil => trivial
  | cons x xs ih =>
    cases xs with
    | nil => trivial
    | cons y ys =>
      simp only [prefixScanGo, IsSorted]
      exact ⟨by omega, ih (acc + x)⟩

theorem prefixScan_sorted (xs : List Nat) : IsSorted (prefixScan xs) :=
  prefixScanGo_sorted 0 xs

/-- Insert `x` into a sorted list (`bitonic_sort_u32` reference oracle). -/
def insertSorted (x : Nat) : List Nat → List Nat
  | [] => [x]
  | y :: ys => if x ≤ y then x :: y :: ys else y :: insertSorted x ys

/-- Reference sorting oracle. -/
def sort : List Nat → List Nat
  | [] => []
  | x :: xs => insertSorted x (sort xs)

theorem insertSorted_length (x : Nat) (xs : List Nat) :
    (insertSorted x xs).length = xs.length + 1 := by
  induction xs with
  | nil => rfl
  | cons y ys ih =>
    unfold insertSorted
    split <;> simp [ih]

theorem sort_length (xs : List Nat) : (sort xs).length = xs.length := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [sort, insertSorted_length, ih]

theorem insertSorted_sum (x : Nat) (xs : List Nat) :
    reduceSum (insertSorted x xs) = x + reduceSum xs := by
  induction xs with
  | nil => simp [insertSorted, reduceSum]
  | cons y ys ih =>
    unfold insertSorted
    split <;> simp [reduceSum, ih] <;> omega

theorem sort_sum (xs : List Nat) : reduceSum (sort xs) = reduceSum xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [sort, insertSorted_sum, reduceSum, ih]

theorem insertSorted_sorted (x : Nat) (xs : List Nat) (h : IsSorted xs) :
    IsSorted (insertSorted x xs) := by
  induction xs with
  | nil => trivial
  | cons y ys ih =>
    unfold insertSorted
    split
    · rename_i hxy
      exact ⟨hxy, h⟩
    · rename_i hxy
      cases ys with
      | nil =>
        simp only [insertSorted, IsSorted]
        exact ⟨by omega, trivial⟩
      | cons z zs =>
        obtain ⟨hyz, hzs⟩ := h
        have ih' := ih hzs
        unfold insertSorted at ih' ⊢
        by_cases hxz : x ≤ z
        · simp only [hxz, ↓reduceIte] at ih' ⊢
          exact ⟨by omega, ih'⟩
        · simp only [hxz, ↓reduceIte] at ih' ⊢
          exact ⟨hyz, ih'⟩

theorem sort_sorted (xs : List Nat) : IsSorted (sort xs) := by
  induction xs with
  | nil => trivial
  | cons x xs ih => exact insertSorted_sorted x (sort xs) ih

theorem insertSorted_mem (x a : Nat) (xs : List Nat) :
    a ∈ insertSorted x xs ↔ a = x ∨ a ∈ xs := by
  induction xs with
  | nil => simp [insertSorted]
  | cons y ys ih =>
    unfold insertSorted
    split
    · simp
    · simp only [List.mem_cons, ih]
      constructor
      · rintro (rfl | rfl | h)
        · exact Or.inr (Or.inl rfl)
        · exact Or.inl rfl
        · exact Or.inr (Or.inr h)
      · rintro (rfl | rfl | h)
        · exact Or.inr (Or.inl rfl)
        · exact Or.inl rfl
        · exact Or.inr (Or.inr h)

theorem sort_mem (a : Nat) (xs : List Nat) : a ∈ sort xs ↔ a ∈ xs := by
  induction xs with
  | nil => simp [sort]
  | cons x xs ih => simp [sort, insertSorted_mem, ih]

end GpuKernelProof
