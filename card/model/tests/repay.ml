(* Repayment disclosures on a few cards: printed the same way by game/repay.js (the engines must match). *)
open Calendar
open Card
open Rules
let ok = function Ok x -> x | Error _ -> failwith "expected Ok"
let day n = Option.get (Day_of_month.day n)
let money c = Printf.sprintf "%s$%d.%02d" (if c < 0 then "-" else "") (abs c / 100) (abs c mod 100)
let rec to_close t s = let s', _, _, st = run_day t s [] in if st = None then to_close t s' else s'
let show label t s =
  let x = List.hd s.State.statements in
  Printf.printf "%s: %s closing %s minimum %s -> %s\n%!" label (Date.to_string x.closed_on) (money x.closing) (money x.minimum)
    (match repayment t s with
     | None -> "no box"
     | Some r -> Printf.sprintf "%s, total %s%s" (match r.months with Some n -> Printf.sprintf "%d payments (shown %s)" n (if n < 24 then Printf.sprintf "%d months" n else Printf.sprintf "%d years" (shown_years n)) | None -> "never")
                   (money r.total) (match r.three with Some (p, tt) -> Printf.sprintf ", 3 years at %s, total %s" (money p) (money tt) | None -> ""))
let card ?(pct = 1.) ?deferred ?(af = 0) rate = ok (Terms.make ?deferred ~annual_fee:af ~limit:1000000 ~rate ~due_day:(day 20) ~minimum:{ default_minimum with percent = pct } ())
let opened t b = ok (open_card t ~on_:(date 2026 1 1) ~balance:b)
let () =
  List.iter (fun (label, rate, bal, pct) -> let t = card ~pct rate in show label t (to_close t (opened t bal)))
    [ ("$1,000 at 24%", 24., 100000, 1.); ("$5,000 at 24%", 24., 500000, 1.); ("$5,000 at 24%, percent 0", 24., 500000, 0.);
      ("$30 at 24%", 24., 3000, 1.); ("$1,000 at 0%", 0., 100000, 1.); ("$2,000 at 18%, 2%", 18., 200000, 2.) ];
  let t = card ~af:55000 24. in show "$2,000 at 24%, $550 annual fee" t (to_close t (opened t 200000));
  let t = card ~deferred:{ d_months = 12; d_min_percent = 1.; d_rate = 24.; d_penalty = true } 24. in
  let s = fst (ok (act t (opened t 0) (Borrow_deferred 150000))) in
  let s = fst (ok (act t s (Borrow 50000))) in
  show "deferred $1,500 for 12 months and $500" t (to_close t s);
  let t = card ~deferred:{ d_months = 18; d_min_percent = 1.; d_rate = 24.; d_penalty = true } 24. in
  show "deferred $1,000 for 18 months alone" t (to_close t (fst (ok (act t (opened t 0) (Borrow_deferred 100000)))));
  let t = card 24. in
  let rec unpaid s n = if n = 0 then s else unpaid (to_close t s) (n - 1) in
  show "never paid for 7 statements (penalty)" t (unpaid (opened t 100000) 7);
  (* two periods paid in full, then a new purchase: no box *)
  let rec full s n = if n = 0 then s else
      let s = to_close t s in
      let x = List.hd s.State.statements in
      let rec upto s = if Date.compare s.State.today x.due < 0 then (let s', _, _, _ = run_day t s [] in upto s') else s in
      let s = upto s in
      let s = if s.State.balance > 0 then fst (ok (act t s (Pay (s.State.balance, noon)))) else s in
      full s (n - 1) in
  let s = full (opened t 100000) 3 in
  let s = fst (ok (act t s (Borrow 80000))) in
  show "periods paid in full, then $800" t (to_close t s)
