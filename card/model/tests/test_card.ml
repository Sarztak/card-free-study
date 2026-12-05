(* Tests for the level 0 card: makers, each rule, hand-worked examples, invariants on good and broken data, and one
   scenario printed as rows (the game must print the same rows: tests/run_tests.sh compares them).
   Each check prints only when it fails; the last line counts passes and failures. Run: card/model/tests/run_tests.sh *)

open Card
open Rules

let passed = ref 0 and failed = ref 0
let check name ok = if ok then incr passed else (incr failed; Printf.printf "FAIL  %s\n" name)
let section s = Printf.printf "-- %s\n" s
let ok = function Ok x -> x | Error _ -> failwith "expected Ok"
let terms ?day_basis ?compounding limit rate = ok (Terms.make ?day_basis ?compounding ~limit ~rate ())
let s0 b = start ~balance:b
let rec days t s n = if n = 0 then s else days t (fst (end_of_day t s)) (n - 1)

let () =
  section "makers";
  check "defaults: 360 days, compounded daily" (let t = terms 100000 24. in t.Terms.day_basis = Days_360 && t.Terms.compounding = Compounded_daily);
  check "limit 0 refused" (Terms.make ~limit:0 ~rate:24. () = Error [ Limit_not_above_zero ]);
  check "negative rate refused" (Terms.make ~limit:100000 ~rate:(-1.) () = Error [ Rate_below_zero ]);
  check "both problems reported" (Terms.make ~limit:(-5) ~rate:(-1.) () = Error [ Limit_not_above_zero; Rate_below_zero ]);
  check "any rate above zero is fine (no cap)" (Result.is_ok (Terms.make ~limit:100000 ~rate:79.9 ()));
  check "zero rate is fine" (Result.is_ok (Terms.make ~limit:100000 ~rate:0. ()));
  check "a negative starting balance is a credit" ((s0 (-500)).balance = -500);

  section "borrow and pay";
  let t = terms 100000 24. in
  check "borrow up to available" (Result.is_ok (borrow t (s0 0) 100000));
  check "borrow past available refused" (borrow t (s0 60000) 50000 = Error (Over_available 40000));
  check "borrow 0 refused" (borrow t (s0 0) 0 = Error Amount_not_above_zero);
  check "pay all" (match pay (s0 50000) 50000 with Ok (s, _) -> s.balance = 0 | _ -> false);
  check "pay 0 refused" (pay (s0 50000) 0 = Error Amount_not_above_zero);

  section "credit balance (paying more than is owed)";
  check "paying more than owed leaves a credit" (match pay (s0 50000) 50001 with Ok (s, _) -> s.balance = -1 | _ -> false);
  check "paying on a zero balance leaves a credit" (match pay (s0 0) 10000 with Ok (s, _) -> s.balance = -10000 | _ -> false);
  check "no cap on paying" (Result.is_ok (pay (s0 0) 100_000_000));
  check "a credit adds to what can be borrowed" (available t (s0 (-10000)) = 110000);
  check "a credit earns no interest" ((days t (s0 (-10000)) 30).balance = -10000 && snd (end_of_day t (s0 (-10000))) = None);
  check "borrowing uses the credit first" (match borrow t (s0 (-10000)) 4000 with Ok (s, _) -> s.balance = -6000 | _ -> false);
  check "borrowing up to limit + credit is allowed" (Result.is_ok (borrow t (s0 (-10000)) 110000));
  check "borrowing past limit + credit refused" (borrow t (s0 (-10000)) 110001 = Error (Over_available 110000));
  check "interest starts only once the credit is used up" (match borrow t (s0 (-10000)) 60000 with
    | Ok (s, _) -> s.balance = 50000 && (fst (end_of_day t s)).balance = 50033 | _ -> false);
  let tn' = terms ~compounding:Not_compounded 100000 24. in
  let owed = days tn' (s0 50000) 30 in
  let over = fst (ok (pay owed (owed.balance + 2500))) in
  check "overpaying clears unpaid interest too (not compounded)" (over.unpaid_interest = 0 && over.balance = -2500);

  section "interest: hand-worked (limit $1,000, 24 %, 360 days, compounded; borrow $500 on day 0)";
  (* day 0: 50000 x 0.24/360 = 33.333 cents -> 33 posted, 0.333 carried
     day 1: 50033 x 0.24/360 = 33.355 + 0.333 = 33.689 -> 33, carry 0.689
     day 2: 50066 x 0.24/360 = 33.377 + 0.689 = 34.066 -> 34, carry 0.066 *)
  let s = fst (ok (borrow t (s0 0) 50000)) in
  let a, r = end_of_day t s in
  check "day 0 interest 33 cents" (a.balance = 50033 && (match r with Some x -> x.amount = 33 | None -> false));
  let b, _ = end_of_day t a in check "day 1 interest 33 cents" (b.balance = 50066);
  let c, _ = end_of_day t b in check "day 2 interest 34 cents" (c.balance = 50100);
  let d30 = days t s 30 in
  let exact = 50000. *. ((1. +. 0.24 /. 360.) ** 30.) in
  check (Printf.sprintf "30 days compounded = %.2f within a cent (got %d)" (exact /. 100.) d30.balance)
    (abs_float (float_of_int d30.balance -. exact) < 1.);
  check "30 days: $510.09 posted, 0.73 of a cent carried (exact $510.0973)" (d30.balance = 51009);
  let t365 = terms ~day_basis:Days_365 100000 24. in
  check "365 days charges less than 360" ((days t365 s 30).balance < d30.balance);
  let tn = terms ~compounding:Not_compounded 100000 24. in
  let n30 = days tn s 30 in
  check "not compounded: 30 x 33.33 cents = $10.00 within a cent" (abs (n30.balance - 51000) <= 1);
  check "compounded charges more than not" (d30.balance > n30.balance);
  check "zero rate charges nothing" ((days (terms 100000 0.) s 30).balance = 50000);
  check "no row on a day with no whole cent" (snd (end_of_day t (s0 100)) = None);

  section "interest uses the limit; paying it frees the limit";
  check "available falls as interest is added" (available t d30 = 100000 - 51009);
  let p = fst (ok (pay d30 1009)) in
  check "paying the interest frees that much" (available t p = 50000);
  let pn = fst (ok (pay n30 n30.unpaid_interest)) in
  check "payment clears unpaid interest first" (pn.unpaid_interest = 0 && pn.balance = 50000);

  section "interest can pass the limit, borrowing can't";
  let full = fst (ok (borrow t (s0 0) 100000)) in
  let over = days t full 10 in
  check "balance above the limit after 10 days" (over.balance > 100000);
  check "available stays at zero" (available t over = 0);
  check "borrowing refused" (borrow t over 1 = Error (Over_available 0));
  check "the whole balance can be paid" (Result.is_ok (pay over over.balance));

  section "invariants";
  let script = [ [ Borrow 50000 ]; []; [ Pay 2000; Borrow 30000 ]; [ Borrow 99999 ]; []; [ Pay 90000 ]; []; [ Borrow 5000 ]; [] ] in
  let run t start = List.fold_left (fun (s, rows, states) acts -> let s', r, _ = run_day t s acts in (s', rows @ r, states @ [ s' ]))
      (start, [], []) script in
  let _, rows, states = run t (s0 0) in
  check "all hold on a normal run" (Invariants.check t ~start:(s0 0) ~rows ~states = []);
  let broken_rows = List.map (fun r -> if r.what = Interest then { r with amount = r.amount + 1 } else r) rows in
  check "Balance_adds_up catches a wrong row" (List.mem Invariants.Balance_adds_up (Invariants.check t ~start:(s0 0) ~rows:broken_rows ~states));
  check "Borrowing_within_limit catches borrowing past the limit"
    (List.mem Invariants.Borrowing_within_limit (Invariants.check t ~start:(s0 0) ~rows:[ { on_day = 0; what = Borrowed; amount = 100001; balance_after = 100001 } ] ~states:[]));
  check "Interest_part_within_balance catches unpaid interest on a credit"
    (List.mem Invariants.Interest_part_within_balance (Invariants.check t ~start:(s0 0) ~rows:[] ~states:[ { (s0 (-100)) with unpaid_interest = 1 } ]));
  check "Carry_below_a_cent catches a carry of 1"
    (List.mem Invariants.Carry_below_a_cent (Invariants.check t ~start:(s0 0) ~rows:[] ~states:[ { (s0 0) with carry = 1. } ]));
  check "Interest_part_within_balance catches too much unpaid interest"
    (List.mem Invariants.Interest_part_within_balance (Invariants.check t ~start:(s0 0) ~rows:[] ~states:[ { (s0 0) with unpaid_interest = 5 } ]));
  check "Rows_in_day_order catches rows out of order"
    (List.mem Invariants.Rows_in_day_order (Invariants.check t ~start:(s0 0) ~rows:(List.rev rows) ~states));

  Printf.printf "%d passed, %d failed\n" !passed !failed;
  if !failed > 0 then exit 1
