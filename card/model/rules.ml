(* ============================================================================================================
   RULES (layer 2): how things happen on a level 0 card, one small function per rule, each tested on its own
   (tests/test_card.ml). A day runs in this order: the person's actions, in the order taken; then the day's interest.
   ============================================================================================================ *)

open Card

(* What can still be borrowed. Never below zero, even when interest has pushed the balance past the limit. *)
let available (t : terms) (s : state) = max 0 (t.Terms.limit - s.balance)

(* The most that can be paid: everything owed. Paying more isn't allowed at level 0 (no credit balance). *)
let payable (s : state) = s.balance

(* The balance interest is worked out on. With compounding, all of it; without, the part that isn't unpaid interest. *)
let interest_base (t : terms) (s : state) = match t.Terms.compounding with
  | Compounded_daily -> s.balance
  | Not_compounded -> s.balance - s.unpaid_interest

(* The daily rate: the yearly rate divided by the issuer's days in the year. *)
let daily_rate (t : terms) = t.Terms.rate /. 100. /. float_of_int (days_in_year t.Terms.day_basis)

type refusal =
  | Amount_not_above_zero
  | Over_available of money            (* what could have been borrowed *)
  | Over_owed of money                 (* what could have been paid *)

(* Borrow: allowed up to what is available. Interest may take the balance past the limit, borrowing may not. *)
let borrow (t : terms) (s : state) a =
  if a <= 0 then Error Amount_not_above_zero
  else if a > available t s then Error (Over_available (available t s))
  else let s' = { s with balance = s.balance + a } in
    Ok (s', { on_day = s.day; what = Borrowed; amount = a; balance_after = s'.balance })

(* Pay: allowed up to what is owed. The payment clears unpaid interest first, then borrowed money. With compounding the
   order changes nothing. Without compounding it matters; the real-world order is not yet confirmed (DEFAULTS.md). Every cent paid
   frees the same amount of limit (interest used the limit too). *)
let pay (s : state) a =
  if a <= 0 then Error Amount_not_above_zero
  else if a > payable s then Error (Over_owed (payable s))
  else let s' = { s with balance = s.balance - a; unpaid_interest = max 0 (s.unpaid_interest - a) } in
    Ok (s', { on_day = s.day; what = Paid; amount = a; balance_after = s'.balance })

let act (t : terms) (s : state) = function Borrow a -> borrow t s a | Pay a -> pay s a

(* End of the day: interest = base x daily rate, plus what was carried from earlier days. Whole cents are added
   to the balance (and to unpaid interest) as one row; the part below a cent is carried. Then the next day starts. *)
let end_of_day (t : terms) (s : state) =
  let exact = float_of_int (interest_base t s) *. daily_rate t +. s.carry in
  let cents = truncate exact in
  let s' = { day = s.day + 1; balance = s.balance + cents; unpaid_interest = s.unpaid_interest + cents;
             carry = exact -. float_of_int cents; interest_so_far = s.interest_so_far + cents } in
  let row = if cents > 0 then Some { on_day = s.day; what = Interest; amount = cents; balance_after = s'.balance } else None in
  (s', row)

(* A whole day: the actions in order (a refused one changes nothing and is reported), then interest. *)
let run_day (t : terms) (s : state) (actions : action list) =
  let s, rows, refused = List.fold_left (fun (s, rows, refused) a -> match act t s a with
    | Ok (s', r) -> (s', r :: rows, refused)
    | Error why -> (s, rows, (a, why) :: refused)) (s, [], []) actions in
  let s', interest = end_of_day t s in
  (s', List.rev (match interest with Some r -> r :: rows | None -> rows), List.rev refused)
