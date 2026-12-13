-- Standalone pure-kernel witness for verina_advanced_68 (runLengthEncoder)
-- Repo: sunblaze-ucb/verina @ 66b3ce5014edafb20cb26b87c681e7f31847249f
-- Class B: Underspecified postcond omits consecutive-distinct-char and positive-count constraints.
-- description.txt:2,8: "return a compressed string where consecutive duplicate characters are replaced
--   by the character followed by its count." /
--   "The output is a string where each sequence of identical characters is replaced by the character followed by its count."
-- On input = "aa" (expected "a2"):
--   (1) Uncompressed run "a1a1" satisfies runLengthEncoder_postcond (in fact the trivial stub
--       mapping every char c -> c ++ "1" satisfies postcond for all valid inputs!);
--   (2) Fabricated zero-count character "z0a2" (inventing 'z' absent from "aa") also satisfies postcond.

@[reducible]
def runLengthEncoder_precond (input : String) : Prop :=
  input.toList.all (fun (c : Char) => !c.isDigit) = true

@[reducible]
def runLengthEncoder_postcond (input : String) (result : String) (_h_precond : runLengthEncoder_precond input) : Prop :=
  let chars : String → List Char := fun s => s.toList

  let parseEncodedString : String → List (Char × Nat) :=
    let rec parseState : List Char → Option Char → Option Nat → List (Char × Nat) → List (Char × Nat) :=
      fun remaining currentChar currentCount acc =>
        match remaining with
        | [] =>
          match currentChar, currentCount with
          | some c, some n => (c, n) :: acc
          | _, _ => acc
        | c :: cs =>
          if c.isDigit then
            match currentChar with
            | none => []
            | some ch =>
              let digit := c.toNat - 48
              let newCount :=
                match currentCount with
                | none => digit
                | some n => n * 10 + digit
              parseState cs currentChar (some newCount) acc
          else
            let newAcc :=
              match currentChar, currentCount with
              | some ch, some n => (ch, n) :: acc
              | _, _ => acc
            parseState cs (some c) none newAcc

    fun s =>
      let result := parseState (chars s) none none []
      result.reverse

  let formatValid : Bool :=
    let rec checkPairs (chars : List Char) (nowDigit : Bool) : Bool :=
      match chars with
      | [] => true
      | c :: cs =>
        if nowDigit && c.isDigit then
          checkPairs cs true
        else
          match cs with
          | [] => false
          | d :: ds =>
            if d.isDigit then
              checkPairs ds true
            else
              false

    checkPairs (chars result) false

  let contentValid : Bool :=
    let pairs := parseEncodedString result
    let expanded := pairs.flatMap (fun (c, n) => List.replicate n c)
    expanded == chars input

  let nonEmptyValid : Bool :=
    input.isEmpty = result.isEmpty

  formatValid && contentValid && nonEmptyValid

theorem verina_advanced_68_rle_spec_bug :
    ∃ h_pre : runLengthEncoder_precond "aa",
      runLengthEncoder_postcond "aa" "a1a1" h_pre ∧
      runLengthEncoder_postcond "aa" "z0a2" h_pre ∧
      ("a1a1" : String) ≠ "a2" ∧
      ("z0a2" : String) ≠ "a2" := by
  refine ⟨by simp [runLengthEncoder_precond] <;> decide,
          by simp [runLengthEncoder_postcond] <;> decide,
          by simp [runLengthEncoder_postcond] <;> decide,
          by decide, by decide⟩

#print axioms verina_advanced_68_rle_spec_bug
