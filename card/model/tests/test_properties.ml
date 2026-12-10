(* ============================================================================================================
   PROPERTY CHECKS (independent of rules.ml's implementation and of the other tests).
   Every property here comes from Regulation Z (12 CFR 1026), bank policy, or arithmetic about money, NOT from the
   engine's own spec. Random cards, random payers, 1-3 years each; every property is checked every day or every
   statement and counted. A violation prints the card's seed, the date and the numbers.
   Usage: ./tp [seed] [cards]      (defaults: seed 1, 80 cards)
   Replay one card: ./tp <card_seed> 1 single
   ============================================================================================================ *)
open Calendar
open Card

(* ---------- bookkeeping ---------- *)
let counts : (string, int ref * int ref) Hashtbl.t = Hashtbl.create 64
let names = ref []
let max_print = 4
let cur = ref ""            (* current card description, for messages *)
let reg name = if not (Hashtbl.mem counts name) then (Hashtbl.add counts name (ref 0, ref 0); names := name :: !names)
let chk name cond msg =
  reg name;
  let (c, v) = Hashtbl.find counts name in
  incr c;
  if not cond then begin
    incr v;
    if !v <= max_print then Printf.printf "VIOLATION [%s] %s\n    %s\n%!" name !cur (msg ())
  end
let note name = reg name  (* registers a property that may have no checks this run *)

let ds = Date.to_string
let fm c = Printf.sprintf "%s$%d.%02d" (if c < 0 then "-" else "") (abs c / 100) (abs c mod 100)

(* ---------- random terms ---------- *)
let rint rng a b = a + Random.State.int rng (b - a + 1)
let rbool rng p = Random.State.float rng 1. < p
let rpick rng l = List.nth l (Random.State.int rng (List.length l))
let rrate rng = rpick rng [ 0.; 9.99; 15.; 19.99; 24.99; 28.49; 29.99; 35.99 ]

let clean_profile = ref false  (* the card is played by the pay-in-full payer with grace (property G1) *)

let gen_terms rng ~clean =
  let rec go tries =
    if tries > 200 then failwith "no valid terms" else
    let limit = rint rng 1000 20000 * 100 in
    let rate = rrate rng in
    let day_basis = if rbool rng 0.5 then Days_360 else Days_365 in
    let compounding = if rbool rng 0.7 then Compounded_daily else Not_compounded in
    let due_day = if rbool rng 0.15 then Day_of_month.last_day else Option.get (Day_of_month.day (rint rng 1 28)) in
    let statement_rule = if rbool rng 0.7 then Days_before_due (rint rng 21 27) else Fixed_day (Option.get (Day_of_month.day (rint rng 1 28))) in
    let minimum = { floor = rpick rng [ 0; 2500; 3500 ]; percent = rpick rng [ 1.; 2.; 3. ];
                    base = (if rbool rng 0.5 then Whole_balance else Without_new_charges);
                    add_over_limit = rbool rng 0.2 } in
    let cutoff = Option.get (Result.to_option (Clock.make ~hour:(rint rng 17 23) ~minute:(rpick rng [ 0; 0; 30; 59 ]))) in
    let late_fee_first = rpick rng [ 0; 2500; 3000 ] and late_fee_repeat = rpick rng [ 0; 3500; 4100 ] in
    let annual_fee = if rbool rng 0.3 then min (limit / 4) (rpick rng [ 3900; 9500; 25000 ]) else 0 in
    let penalty_rate = if rbool rng 0.3 then Some (Some (Float.max 30. (rate +. 1.))) else if rbool rng 0.1 then Some None else None in
    let grace = if clean then Grace_period (rint rng 1 2) else rpick rng [ No_grace_period; Grace_period 1; Grace_period 1; Grace_period 2 ] in
    let nmore = if clean then rint rng 0 1 else rint rng 0 2 in
    let more_balances = List.init nmore (fun i ->
      { name = Printf.sprintf "B%d" i; rate = rrate rng; grace = rbool rng 0.3;
        cap = (if rbool rng 0.4 then Some (limit / 3) else None);
        fee = (if rbool rng 0.6 then Some { flat = 1000; percent_of = 5.; into_first = rbool rng 0.3 } else None);
        penalty = rbool rng 0.8; offer = (if rbool rng 0.2 then Some { offer_rate = 0.; months = rint rng 6 15 } else None);
        min_percent = rpick rng [ 1.; 2. ] }) in
    let dplan () = { d_months = rpick rng [ 6; 6; 12; 18 ]; d_min_percent = rpick rng [ 1.; 3.5 ]; d_rate = (if rbool rng 0.7 then rate else rrate rng); d_penalty = rbool rng 0.8 } in
    let pplan () = { p_months = rpick rng [ 6; 12; 15 ]; p_rate = (if clean then 0. else rpick rng [ 0.; 0.; 5.99; 9.99 ]); p_after_rate = (if rbool rng 0.7 then rate else rrate rng); p_min_percent = rpick rng [ 1.; 2. ]; p_penalty = rbool rng 0.8 } in
    let tplan () = { t_months = (if rbool rng 0.25 then None else Some (rpick rng [ 6; 12; 18 ])); t_rate = rpick rng [ 0.; 0.; 3.99 ];
                     t_after_rate = (if rbool rng 0.7 then rate else rrate rng); t_min_percent = rpick rng [ 1.; 2. ]; t_penalty = rbool rng 0.8;
                     t_fee = { flat = 500; percent_of = rpick rng [ 3.; 5. ]; into_first = rbool rng 0.3 } } in
    let nd = rint rng 0 2 and np = rint rng 0 2 and nt = if clean then 0 else rint rng 0 2 in
    let deferred = List.init nd (fun _ -> dplan ()) and promo = List.init np (fun _ -> pplan ())
    and transfer = List.init nt (fun _ -> tplan ()) in
    let opt l = match l with [] -> (None, []) | x :: r -> (Some x, r) in
    let d1, dr = opt deferred and p1, pr = opt promo and t1, tr = opt transfer in
    let first_offer = if rbool rng 0.25 then Some { offer_rate = rpick rng [ 0.; 0.; 4.99 ]; months = rint rng 6 18 } else None in
    let r = Terms.make ~day_basis ~compounding ~statement_rule ~minimum_interest:(rpick rng [ 0; 0; 50; 200 ])
        ~credit_cap:(rpick rng [ None; None; Some 0; Some limit ]) ~minimum ~cutoff ~late_fee_first ~late_fee_repeat ~annual_fee
        ?penalty_rate ~review_return:(if rbool rng 0.7 then Next_statement_period else Days_after_review (rint rng 0 45))
        ~grace ~more_balances ~minimum_to:(rpick rng [ Lowest_rate_first; In_proportion; Highest_rate_first ])
        ~judged_on:(if rbool rng 0.75 then Payment_day else Statement_first)
        ~equal_rates:(if rbool rng 0.6 then Share_in_proportion else Soonest_end_first)
        ?deferred:d1 ~more_deferred:dr ~deferred_rank:(if rbool rng 0.7 then Deferred_at_zero else Deferred_at_its_rate)
        ?promo:p1 ~more_promo:pr ?transfer_offer:t1 ~more_transfer_offers:tr
        ~plans_left_out_of_grace:(rbool rng 0.7) ~floor_ordinary_only:(rbool rng 0.7) ?first_offer
        ~limit ~rate ~due_day () in
    match r with Ok t -> t | Error _ -> go (tries + 1)
  in go 0

let describe (t : terms) =
  Printf.sprintf "limit=%s rate=%.2f basis=%s comp=%s due=%s stmt=%s grace=%s pen=%s cutoff=%02d:%02d bal=[%s] D=[%s] P=[%s] T=[%s] minto=%s judged=%s eq=%s drank=%s plansOut=%b floorOrd=%b"
    (fm t.Terms.limit) t.rate (match t.day_basis with Days_360 -> "360" | Days_365 -> "365")
    (match t.compounding with Compounded_daily -> "daily" | Not_compounded -> "none")
    (match t.due_day with Day_of_month.Day n -> string_of_int n | Day_of_month.Last_day -> "last")
    (match t.statement_rule with Days_before_due n -> Printf.sprintf "%dbefore" n | Fixed_day (Day_of_month.Day n) -> Printf.sprintf "fixed%d" n | Fixed_day _ -> "fixedlast")
    (match t.grace with No_grace_period -> "none" | Grace_period n -> string_of_int n)
    (match t.penalty_rate with Some p -> Printf.sprintf "%.2f" p | None -> "none")
    t.cutoff.Clock.hour t.cutoff.Clock.minute
    (String.concat ";" (List.map (fun (b : balance_rule) -> Printf.sprintf "%s %.2f%s%s%s" b.name b.rate (if b.grace then " g" else "")
       (match b.offer with Some o -> Printf.sprintf " offer %.2f/%dm" o.offer_rate o.months | None -> "") (if b.penalty then "" else " nopen")) t.balances))
    (String.concat ";" (List.map (fun d -> Printf.sprintf "%dm@%.2f min%.1f%s" d.d_months d.d_rate d.d_min_percent (if d.d_penalty then "" else " nopen")) t.deferred))
    (String.concat ";" (List.map (fun p -> Printf.sprintf "%dm@%.2f->%.2f" p.p_months p.p_rate p.p_after_rate) t.promo))
    (String.concat ";" (List.map (fun x -> Printf.sprintf "%s@%.2f->%.2f" (match x.t_months with Some m -> string_of_int m ^ "m" | None -> "nooffer") x.t_rate x.t_after_rate) t.transfer_offer))
    (match t.minimum_to with Lowest_rate_first -> "low" | In_proportion -> "prop" | Highest_rate_first -> "high")
    (match t.judged_on with Payment_day -> "payday" | Statement_first -> "stmtfirst")
    (match t.equal_rates with Share_in_proportion -> "prop" | Soonest_end_first -> "soonest")
    (match t.deferred_rank with Deferred_at_zero -> "zero" | Deferred_at_its_rate -> "own")
    t.plans_left_out_of_grace t.floor_ordinary_only

(* ---------- independent calendar facts ---------- *)
let last_of_month (d : date) = Option.get (Date.make d.Date.year d.Date.month (days_in d.Date.year d.Date.month))
let max_date a b = if Date.compare a b >= 0 then a else b
(* The statement date in month m under the card's rule; the due date that follows a statement date. *)
let close_in_month (t : terms) y m = match t.Terms.statement_rule with
  | Days_before_due n -> add_days (Option.get (Date.make y m (day_in y m t.due_day))) (-n)
  | Fixed_day k -> Option.get (Date.make y m (day_in y m k))
let due_of_close (t : terms) (c : date) = match t.Terms.statement_rule with
  | Days_before_due n -> add_days c n
  | Fixed_day _ -> let rec go d = if d.Date.day = day_in d.Date.year d.Date.month t.due_day then d else go (Date.next d) in go (Date.next c)
(* all statement dates from about a year before d0 to five years after, sorted *)
let closes_around (t : terms) (d0 : date) =
  let l = List.concat_map (fun y -> List.map (fun m -> close_in_month t y m) all_months) [ d0.Date.year - 1; d0.Date.year; d0.Date.year + 1; d0.Date.year + 2; d0.Date.year + 3; d0.Date.year + 4 ] in
  List.sort_uniq Date.compare l

(* 12 CFR 1026.53(b)(1)(i) with comment 53(b)-2: the two billing cycles immediately preceding expiration are the last
   cycle in which a payment due date falls on or before the expiration date, and the cycle before it. Returns the first
   day of the earlier of those two cycles. *)
let l2_memo : (date, date option) Hashtbl.t = Hashtbl.create 64
let rec last_two_start (t : terms) ~(ends_on : date) =
  match Hashtbl.find_opt l2_memo ends_on with Some r -> r | None ->
  let r = last_two_start_raw t ~ends_on in Hashtbl.replace l2_memo ends_on r; r
and last_two_start_raw (t : terms) ~(ends_on : date) =
  let cs = Array.of_list (closes_around t ends_on) in
  let n = Array.length cs in
  let best = ref None in
  for i = 0 to n - 1 do
    let d = due_of_close t cs.(i) in
    if Date.compare d ends_on <= 0 then begin
      (* cycle j containing d: cs.(j-1) < d <= cs.(j) *)
      let j = ref (-1) in
      for k = 1 to n - 1 do if !j < 0 && Date.compare cs.(k - 1) d < 0 && Date.compare d cs.(k) <= 0 then j := k done;
      if !j >= 2 then best := Some (Date.next cs.(!j - 2))
    end
  done;
  !best

(* ---------- the legal maximum rate for a balance on a day (independent of the engine) ----------
   ordinary balance: its rate, or its offer's rate within the offer months from opening (1026.55(b)(1));
   promo/transfer lot: its plan rate until its end date, the disclosed rate after;
   deferred lot: the plan rate (interest is held, not charged, until the end date or the 60-day penalty);
   penalty rate: only while the penalty stage is in force (1026.55(b)(4)), on balances it applies to.
   One day of slack either side of every date. *)
let near a b = abs (if Date.compare a b <= 0 then days_between a b else days_between b a) <= 1
let legal_rate (t : terms) ~opened ~(penalty : bool) (i : int) (p : part) (d : date) =
  let nb = List.length t.Terms.balances in
  let pen applies r = if penalty && applies then (match t.penalty_rate with Some pr -> Float.max r pr | None -> r) else r in
  let around ends before after = if near d ends then Float.max before after else if Date.compare d ends < 0 then before else after in
  if i < nb then
    let b = List.nth t.balances i in
    let r = match b.offer with
      | Some o -> around (add_months opened o.months) o.offer_rate b.rate
      | None -> b.rate in
    pen b.penalty r
  else match p.lot with
    | None -> pen true (List.fold_left (fun a (b : balance_rule) -> Float.max a b.rate) 0. t.balances)
    | Some l ->
      if l.deferred then let pl = List.nth t.deferred l.plan in pen pl.d_penalty pl.d_rate
      else if l.transfer then let pl = List.nth t.transfer_offer l.plan in
        (match pl.t_months with None -> pen pl.t_penalty pl.t_after_rate
                              | Some _ -> pen pl.t_penalty (around l.ends_on pl.t_rate pl.t_after_rate))
      else let pl = List.nth t.promo l.plan in pen pl.p_penalty (around l.ends_on pl.p_rate pl.p_after_rate)

let plan_months (t : terms) (l : lot) =
  if l.deferred then Some (List.nth t.Terms.deferred l.plan).d_months
  else if l.transfer then (List.nth t.Terms.transfer_offer l.plan).t_months
  else Some (List.nth t.Terms.promo l.plan).p_months

let is_penalty (s : State.t) = match s.stage with Penalty _ -> true | _ -> false
let is_normal (s : State.t) = match s.stage with Normal -> true | _ -> false

(* ---------- the independent ledger of amounts due (oldest first) ---------- *)
type ldue = { closed : date; due_on : date; deadline : date; stmt_min : int; mutable left : int; mutable missed : bool; mutable judged : bool; zero : bool }

(* ---------- one card ---------- *)
type payer = Full | Minimum | Late | Nothing | Partial | Wild

let payer_name = function Full -> "full" | Minimum -> "min" | Late -> "late" | Nothing -> "nothing" | Partial -> "partial" | Wild -> "wild"

let run_card ~verbose seed =
  let rng = Random.State.make [| seed |] in
  let clean = rbool rng 0.2 in
  clean_profile := clean; Hashtbl.reset l2_memo;
  let t = gen_terms rng ~clean in
  let opened = add_days (date 2024 1 1) (rint rng 0 700) in
  let start_bal = if (not clean) && rbool rng 0.15 then rint rng 1 (t.Terms.limit / 100) * 100 else 0 in
  let days = rint rng 365 1095 in
  cur := Printf.sprintf "card_seed=%d%s opened=%s start=%s {%s}" seed (if clean then " CLEAN" else "") (ds opened) (fm start_bal) (describe t);
  if verbose then print_endline !cur;
  match Rules.open_card t ~on_:opened ~balance:start_bal with
  | Error _ -> chk "open_card accepts valid terms" false (fun () -> "open_card refused")
  | Ok s0 ->
  let nb = List.length t.Terms.balances in
  let basis = float_of_int (days_in_year t.day_basis) in
  let cutoff = clock_minutes t.cutoff in
  let s = ref s0 in
  let my_balance = ref start_bal in
  let ledger : ldue list ref = ref [] in
  let scheduled : (date * int * clock) list ref = ref [] in   (* my planned payments *)
  let payer = ref (rpick rng [ Full; Minimum; Late; Nothing; Partial; Wild ]) in
  let clears_deferred = rbool rng 0.6 in
  (* a story for the whole card: random payers, or miss until the penalty then pay minimums on time, or stop paying *)
  let story = if clean then `Random else (let x = Random.State.float rng 1. in if x < 0.2 then `Pen_then_good (rint rng 3 4) else if x < 0.3 then `Stop (rint rng 2 8) else `Random) in
  let nstmt = ref 0 in
  (* a period in which nothing was ever owed: no interest at all on its statement *)
  let owed_nothing = ref false in
  let cleared_try = Hashtbl.create 8 in
  let expect_cleared = ref [] in
  (* per part, this statement period: the bound on interest (sum of amount x legal rate / basis) *)
  let bound = Hashtbl.create 16 and prev_last = Hashtbl.create 16 and held_at_start = Hashtbl.create 16 in
  let get h i = try Hashtbl.find h i with Not_found -> 0. in
  let per_int = Hashtbl.create 16 in                           (* interest rows by part this period *)
  let period_rows = ref [] in
  let stmts : Statement.t list ref = ref [] in
  let last_late_fee_cycle = ref None in
  let annual_days = ref [] in
  let first_year_annual = ref 0 in
  (* deferred lots: index -> (zero_by_end_day option, saw_non_normal, max built, interest charged) *)
  let lot_zero_on = Hashtbl.create 8 and lot_nonnormal = Hashtbl.create 8 and lot_charged = Hashtbl.create 8 and lot_built_end = Hashtbl.create 8 in
  let pen_start = ref None and streak = ref 0 and streak_alive = ref true and six_at = ref None in
  let co_must_flagged = ref false in
  let charged_off_days = ref 0 in
  let d = ref 0 in
  let rclock () =
    if !clean_profile || rbool rng 0.75 then Option.get (Result.to_option (Clock.make ~hour:(rint rng 6 16) ~minute:(rint rng 0 59)))
    else Option.get (Result.to_option (Clock.make ~hour:(rint rng 6 23) ~minute:(rint rng 0 59))) in
  let before_cut (c : clock) = clock_minutes c < cutoff in
  (try while !d < days do
    incr d;
    let st0 = !s in
    let today = st0.today in
    let off = st0.charged_off <> None in
    (* ---- choose today's actions ---- *)
    let pays = List.filter (fun (dd, _, _) -> Date.compare dd today = 0) !scheduled in
    scheduled := List.filter (fun (dd, _, _) -> Date.compare dd today <> 0) !scheduled;
    let pay_actions = List.map (fun (_, a, c) -> (a, c)) pays in
    let pay_actions = ref pay_actions in
    (* the deferred clearer (1026.53(b)): in a lot's last two cycles pay what is due plus every lot then in its window *)
    if clears_deferred && not off && is_normal st0 then begin
      let in_window = List.filteri (fun j (p : part) -> match p.lot with
        | Some l when l.deferred && not l.ended && p.amount > 0 ->
          (match last_two_start t ~ends_on:l.ends_on with
           | Some w -> Date.compare today w >= 0 && Date.compare today l.ends_on <= 0 && Date.compare today (add_days l.ends_on (-3)) <= 0 && not (Hashtbl.mem cleared_try j)
           | None -> false)
        | _ -> false) st0.parts in
      if in_window <> [] && rbool rng 0.15 then begin
        let idx = List.concat (List.mapi (fun j (p : part) -> if List.memq p in_window then [ j ] else []) st0.parts) in
        let amt = List.fold_left (fun a (p : part) -> a + p.amount) 0 in_window + List.fold_left (fun a (x : due) -> a + x.left) 0 st0.dues + max 0 (List.length st0.pending) * 0 + 100 in
        List.iter (fun j -> Hashtbl.replace cleared_try j ()) idx;
        let c = Option.get (Result.to_option (Clock.make ~hour:10 ~minute:0)) in
        pay_actions := (amt, c) :: !pay_actions;
        expect_cleared := (today, idx) :: !expect_cleared
      end
    end;
    (* random extra payments *)
    if (not clean) && story = `Random && rbool rng 0.03 && st0.balance > 0 then
      pay_actions := (max 1 (rint rng 1 (max 1 (st0.balance * 11 / 10))), rclock ()) :: !pay_actions;
    (* purchases *)
    let purchases =
      if off || (match story with `Stop k -> !nstmt > k | _ -> false) || not (rbool rng (if clean then 0.12 else 0.18)) then [] else begin
        let amt = rint rng 10 (max 11 (min 2000 (t.limit / 100 / 6))) * 100 in
        let opts = [ `A ] @ (if clean then [] else List.init (nb - 1) (fun i -> `B (i + 1)))
                   @ List.init (List.length t.deferred) (fun k -> `D k)
                   @ (if clean then List.concat (List.mapi (fun k (p : promo_plan) -> if p.p_rate = 0. then [ `P k ] else []) t.promo) else List.init (List.length t.promo) (fun k -> `P k))
                   @ List.init (List.length t.transfer_offer) (fun k -> `T k) in
        match rpick rng opts with
        | `A -> [ Borrow amt ] | `B i -> [ Borrow_in (i, amt) ]
        | `D k -> [ Under_plan (Deferred_purchase, k, amt) ] | `P k -> [ Under_plan (Promo_purchase, k, amt) ]
        | `T k -> [ Under_plan (Plan_transfer, k, amt) ]
      end in
    let acts = List.map (fun (a, c) -> Pay (a, c)) !pay_actions @ purchases in
    let s1, rows, refused, stmt = Rules.run_day t st0 acts in
    (match Sys.getenv_opt "TRACE_FROM", Sys.getenv_opt "TRACE_TO" with
     | Some a, Some b when ds today >= a && ds today <= b ->
       Printf.printf "TRACE %s stage=%s bal %s->%s acts=[%s] rows=[%s] refused=%d dues0=[%s] dues1=[%s] pending0=%d stmt=%s acc=%.3f\n" (ds today)
         (match st0.stage with Normal -> "N" | Notice_given _ -> "G" | Penalty _ -> "P") (fm st0.balance) (fm s1.balance)
         (String.concat "," (List.map (function Pay (x, c) -> Printf.sprintf "pay %s@%02d:%02d" (fm x) c.Clock.hour c.Clock.minute | Borrow x -> "buy " ^ fm x | Borrow_in (i, x) -> Printf.sprintf "buy%d %s" i (fm x) | Under_plan (_, k, x) -> Printf.sprintf "plan%d %s" k (fm x) | _ -> "?") acts))
         (String.concat "," (List.map (fun (r : Row.t) -> Printf.sprintf "%s %s%s" (match r.what with Interest -> "int" | Paid -> "paid" | Borrowed -> "borrow" | Late_fee -> "late" | Annual_fee -> "annual" | Transaction_fee -> "txn") (fm r.amount) (match r.part with Some p -> Printf.sprintf "/%d" p | None -> "")) rows))
         (List.length refused)
         (String.concat ";" (List.map (fun (x : due) -> Printf.sprintf "%s %s" (ds x.due_on) (fm x.left)) st0.dues))
         (String.concat ";" (List.map (fun (x : due) -> Printf.sprintf "%s %s" (ds x.due_on) (fm x.left)) s1.dues))
         (List.length st0.pending)
         (match stmt with Some st -> Printf.sprintf "close %s min %s past %s due %s" (fm st.closing) (fm st.minimum) (fm st.past_due) (ds st.due) | None -> "-") s1.accrued;
       (match Sys.getenv_opt "TRACE_PART" with Some k -> let k = int_of_string k in (match List.nth_opt s1.parts k with Some p -> Printf.printf "   part %d amt %s acc %.3f %s\n" k (fm p.amount) p.accrued (match p.lot with Some l -> Printf.sprintf "lot bought %s ends %s ended %b deferred %b transfer %b" (ds l.bought_on) (ds l.ends_on) l.ended l.deferred l.transfer | None -> "") | None -> ()) | None -> ())
     | _ -> ());
    s := s1;
    let is_refused a c = List.exists (fun (b, _) -> match b with Pay (x, cc) -> x = a && clock_minutes cc = clock_minutes c | _ -> false) refused in
    let rows_of w = List.filter (fun (r : Row.t) -> r.what = w) rows in
    let sum_rows l = List.fold_left (fun a (r : Row.t) -> a + r.amount) 0 l in
    (* ===== charge-off: nothing happens after it ===== *)
    if off then begin
      incr charged_off_days;
      chk "CO2 nothing happens after charge-off (no rows, no statement, balance fixed)" (rows = [] && stmt = None && s1.balance = st0.balance)
        (fun () -> Printf.sprintf "%s rows=%d stmt=%b bal %s -> %s" (ds today) (List.length rows) (stmt <> None) (fm st0.balance) (fm s1.balance));
      if !charged_off_days > 40 then raise Exit
    end;
    (* ===== refusals ===== *)
    List.iter (fun (a, why) -> match a, why with
      | Pay (amt, _), r ->
        chk "PAY3 a payment is never refused (except over a credit cap / charged off)"
          (match r with Rules.Over_credit_cap _ -> List.fold_left (fun a x -> match x with Pay (y, _) -> a + y | _ -> a) 0 acts > max 0 st0.balance + (match t.credit_cap with Some c -> c | None -> max_int / 2) | Rules.Charged_off -> off | _ -> false)
          (fun () -> Printf.sprintf "%s pay %s refused (%s), balance %s, credit cap %s, other actions today %d" (ds today) (fm amt) (match r with Rules.Over_credit_cap c -> "over credit cap " ^ fm c | Rules.Over_available c -> "over available " ^ fm c | _ -> "other") (fm st0.balance) (match t.credit_cap with Some c -> fm c | None -> "none") (List.length acts))
      | (Borrow amt | Borrow_in (_, amt) | Under_plan (_, _, amt)), Rules.Over_available _ ->
        let cap_left = match a with Borrow_in (i, _) -> (match (List.nth t.balances i).cap with Some c -> c - (List.nth st0.parts i).amount | None -> max_int) | Borrow _ -> (match (List.hd t.balances).cap with Some c -> c - (List.hd st0.parts).amount | None -> max_int) | _ -> max_int in
        chk "BR2 a purchase within the available credit (and the balance's cap) is not refused as over the limit" (amt > min cap_left (t.limit - st0.balance))
          (fun () -> Printf.sprintf "%s %s %s refused over available (%s); limit %s balance %s; other actions %d" (ds today) (match a with Borrow _ -> "borrow A" | Borrow_in (i, _) -> "borrow_in " ^ string_of_int i | Under_plan (Deferred_purchase, k, _) -> "deferred plan " ^ string_of_int k | Under_plan (Promo_purchase, k, _) -> "promo plan " ^ string_of_int k | Under_plan (Plan_transfer, k, _) -> "transfer " ^ string_of_int k | _ -> "?") (fm amt) (match why with Rules.Over_available c -> fm c | _ -> "") (fm t.limit) (fm st0.balance) (List.length acts))
      | _ -> ()) refused;
    (* ===== P1: the money adds up, row by row ===== *)
    let signed (r : Row.t) = match r.what with Paid -> - r.amount | _ -> r.amount in
    let ok_chain = ref true and run = ref st0.balance in
    List.iter (fun (r : Row.t) -> run := !run + signed r; if r.balance_after <> !run then ok_chain := false) rows;
    chk "P1 each row's balance_after = previous balance +/- the row" !ok_chain (fun () -> Printf.sprintf "%s rows don't chain from %s" (ds today) (fm st0.balance));
    my_balance := !my_balance + List.fold_left (fun a r -> a + signed r) 0 rows;
    chk "P2 balance = start + borrowed + interest + fees - payments (all rows ever)" (!my_balance = s1.balance)
      (fun () -> Printf.sprintf "%s engine %s, rows give %s" (ds today) (fm s1.balance) (fm !my_balance));
    (* ===== payments post in full, on the right day (1026.10(a),(b)) ===== *)
    let tomorrow = Date.next today in
    let ok_pays = List.filter (fun (a, c) -> not (is_refused a c)) !pay_actions in
    let before = List.map fst (List.filter (fun (_, c) -> before_cut c) ok_pays)
    and after = List.map fst (List.filter (fun (_, c) -> not (before_cut c)) ok_pays) in
    let paid_rows = rows_of Paid in
    let paid_on dd = List.sort compare (List.map (fun (r : Row.t) -> r.amount) (List.filter (fun (r : Row.t) -> Date.compare r.on_ dd = 0) paid_rows)) in
    if not off then
    chk "PAY1 a payment before the cut-off is credited that day, one after it the next day (before that day's interest), in full"
      (paid_on today = List.sort compare before && paid_on tomorrow = List.sort compare after
       && List.length paid_rows = List.length before + List.length after)
      (fun () -> Printf.sprintf "%s actions [%s]; posted [%s]" (ds today) (String.concat "," (List.map (fun (a, c) -> Printf.sprintf "%s@%02d:%02d" (fm a) c.Clock.hour c.Clock.minute) !pay_actions))
        (String.concat "," (List.map (fun (r : Row.t) -> fm r.amount ^ " on " ^ ds r.on_) paid_rows)));
    let counted_today = before in
    (* ===== purchases never take the balance past the limit ===== *)
    List.iter (fun (r : Row.t) -> if r.what = Borrowed then
      chk "BR1 a purchase never takes the balance above the limit" (r.balance_after <= t.limit)
        (fun () -> Printf.sprintf "%s borrow %s -> balance %s, limit %s" (ds today) (fm r.amount) (fm r.balance_after) (fm t.limit))) rows;
    (* transaction fees *)
    List.iter (fun (r : Row.t) -> if r.what = Transaction_fee then begin
      let borrows = List.filter (fun (b : Row.t) -> b.what = Borrowed) rows in
      let max_fee = List.fold_left (fun a (b : Row.t) -> max a (max 1000 (int_of_float (Float.ceil (float b.amount *. 0.05))))) 0 borrows in
      chk "F4 a transaction fee only comes with a transaction, at most max(flat, % of it)" (borrows <> [] && r.amount <= max_fee + 1)
        (fun () -> Printf.sprintf "%s fee %s with %d transactions (max %s)" (ds today) (fm r.amount) (List.length borrows) (fm max_fee)) end) rows;
    (* ===== the ledger: payments counted today reduce dues oldest first ===== *)
    let cnt = ref (List.fold_left ( + ) 0 counted_today) in
    if not off then List.iter (fun l -> let x = min l.left !cnt in l.left <- l.left - x; cnt := !cnt - x) !ledger;
    (* deadlines judged at the end of the day, after the day's payments made before the cut-off *)
    if not off then List.iter (fun l -> if Date.compare l.deadline today = 0 && not l.judged then begin
      l.judged <- true; if l.left > 0 then l.missed <- true end) !ledger;
    (* late fee checks (1026.52(b)) *)
    let lf = rows_of Late_fee in
    List.iter (fun (r : Row.t) ->
      let missed_yesterday = List.filter (fun l -> l.missed && Date.compare (Date.next l.deadline) r.on_ = 0) !ledger in
      chk "F1 a late fee only the day after a deadline that passed with the minimum unpaid (1026.52(b), 10(d))" (missed_yesterday <> [])
        (fun () -> Printf.sprintf "%s late fee %s, no missed deadline the day before (ledger: %s) (engine dues at start: %s)" (ds r.on_) (fm r.amount)
          (String.concat "; " (List.map (fun l -> Printf.sprintf "due %s deadline %s left %s missed %b" (ds l.due_on) (ds l.deadline) (fm l.left) l.missed) !ledger))
          (String.concat "; " (List.map (fun (x : due) -> Printf.sprintf "due %s deadline %s left %s" (ds x.due_on) (ds x.deadline) (fm x.left)) st0.dues)));
      let m = List.fold_left (fun a l -> max a l.stmt_min) 0 missed_yesterday in
      chk "F2 late fee <= the missed minimum (1026.52(b)(2)(i)(A))" (missed_yesterday = [] || r.amount <= m)
        (fun () -> Printf.sprintf "%s late fee %s > minimum %s" (ds today) (fm r.amount) (fm m));
      let cyc = List.length !stmts in
      let repeat_ok = match !last_late_fee_cycle with Some c -> cyc - c <= 6 | None -> false in
      chk "F3 late fee <= safe harbor; the repeat amount only within six cycles of an earlier late fee (1026.52(b)(1)(ii))"
        (r.amount <= safe_harbor_repeat && (r.amount <= safe_harbor_first || repeat_ok))
        (fun () -> Printf.sprintf "%s late fee %s; last late fee cycle %s, now cycle %d" (ds today) (fm r.amount) (match !last_late_fee_cycle with Some c -> string_of_int c | None -> "none") cyc);
      last_late_fee_cycle := Some cyc) lf;
    let missed_today = List.filter (fun l -> l.missed && Date.compare l.deadline today = 0) !ledger in
    chk "F5 at most one late fee per missed minimum (1026.52(b)(2)(ii))" (List.length lf <= List.length missed_today)
      (fun () -> Printf.sprintf "%s %d late fees for %d missed minimums" (ds today) (List.length lf) (List.length missed_today));
    (* annual fee (1026.52(a)) *)
    List.iter (fun (r : Row.t) -> let today = r.on_ in
      let anniv = today.Date.day = opened.Date.day && today.Date.month = opened.Date.month
                  || (opened.Date.month = Feb && opened.Date.day = 29 && today.Date.month = Feb && today.Date.day = 28 && not (is_leap today.Date.year)) in
      chk "F6 the annual fee only on the opening day or an anniversary, once a year, the disclosed amount"
        ((Date.compare today opened = 0 || anniv) && r.amount = t.annual_fee && not (List.exists (fun x -> days_between x today < 360) !annual_days))
        (fun () -> Printf.sprintf "%s annual fee %s (opened %s)" (ds today) (fm r.amount) (ds opened));
      annual_days := today :: !annual_days;
      if days_between opened today < 365 then first_year_annual := !first_year_annual + r.amount) (rows_of Annual_fee);
    chk "F7 first-year fees (annual) <= 25% of the limit (1026.52(a))" (4 * !first_year_annual <= t.limit)
      (fun () -> Printf.sprintf "%s first-year fees %s, limit %s" (ds today) (fm !first_year_annual) (fm t.limit));
    if st0.balance > 0 || s1.balance > 0 || s1.accrued > 0. || List.exists (fun (p : part) -> match p.lot with Some l -> l.built > 0. | None -> false) s1.parts then owed_nothing := false;
    (* ===== interest only on money owed: no build-up on $0 or a credit ===== *)
    let tot_built (s : State.t) = List.fold_left (fun a (p : part) -> a +. (match p.lot with Some l -> l.built | None -> 0.)) s.accrued s.parts in
    if st0.balance <= 0 && s1.balance <= 0 && stmt = None && float s1.balance +. s1.accrued <= 0. && float st0.balance +. st0.accrued <= 0. then
      chk "I1 while the card owes nothing net: no held interest builds, and unbilled interest grows only by compounding on itself (a credit offsets no balance's interest)"
        (tot_built s1 -. s1.accrued <= tot_built st0 -. st0.accrued +. 1e-9 && s1.accrued <= st0.accrued *. 1.002 +. 1e-9)
        (fun () -> Printf.sprintf "%s balance %s/%s, accrued+held %.4f -> %.4f; parts: %s; window %s" (ds today) (fm st0.balance) (fm s1.balance) (tot_built st0) (tot_built s1)
          (String.concat "; " (List.map (fun (p : part) -> Printf.sprintf "amt %s acc %.4f pd %.6f hn %.4f%s" (fm p.amount) p.accrued p.per_dollar p.held_new (match p.lot with Some l -> Printf.sprintf " built %.4f%s" l.built (if l.deferred then " D" else "") | None -> "")) s1.parts))
          (match s1.window with Some w -> Printf.sprintf "stmt %s paid %s deadline %s" (fm w.statement) (fm w.paid) (ds w.deadline) | None -> "none"));
    (* per-part daily bound and held-interest checks *)
    let pen = is_penalty st0 || is_penalty s1 in
    List.iteri (fun i (p1 : part) ->
      let a0 = match List.nth_opt st0.parts i with Some p -> p.amount | None -> 0 in
      (* payments made after the cut-off post at the start of tomorrow, after today's interest: add them back *)
      let late_paid = List.fold_left ( + ) 0 after in
      let m = float (max a0 (p1.amount + late_paid)) in
      let r = legal_rate t ~opened ~penalty:pen i p1 today in
      Hashtbl.replace bound i (get bound i +. m *. r /. 100. /. basis);
      Hashtbl.replace prev_last i (m *. r /. 100. /. basis);
      match p1.lot with
      | Some l when l.deferred ->
        let b0 = match List.nth_opt st0.parts i with Some { lot = Some l0; _ } -> l0.built | _ -> 0. in
        let ended0 = match List.nth_opt st0.parts i with Some { lot = Some l0; _ } -> l0.ended | _ -> false in
        let pl = List.nth t.deferred l.plan in
        let rmax = match t.penalty_rate with Some pr when pen -> Float.max pl.d_rate pr | _ -> pl.d_rate in
        chk "D1 held deferred interest grows at most amount x rate / basis per day (no interest on held interest, none at $0)"
          (l.built -. b0 <= m *. rmax /. 100. /. basis +. 1e-6)
          (fun () -> Printf.sprintf "%s lot %d (bought %s ends %s) amount %s->%s held %.4f -> %.4f (+%.4f, allowed %.4f)" (ds today) i (ds l.bought_on) (ds l.ends_on) (fm a0) (fm p1.amount) b0 l.built (l.built -. b0) (m *. rmax /. 100. /. basis));
        if ended0 then chk "D2 nothing is held on a deferred balance after its end date" (l.built <= b0 +. 1e-9)
          (fun () -> Printf.sprintf "%s lot %d ended %s, held %.4f -> %.4f" (ds today) i (ds l.ends_on) b0 l.built);
        (* the plan's months: at least 6 (1026.55(b)(1)), ending as disclosed *)
        if Date.compare l.bought_on today = 0 || a0 = 0 && p1.amount > 0 then begin
          let want = add_months l.bought_on pl.d_months in
          chk "D3 a deferred balance ends d_months after its purchase (>= 6 months, 1026.55(b)(1))" (near l.ends_on want && pl.d_months >= 6)
            (fun () -> Printf.sprintf "lot %d bought %s ends %s, expected about %s" i (ds l.bought_on) (ds l.ends_on) (ds want));
          (match last_two_start t ~ends_on:l.ends_on with
           | Some w -> let w' = max_date w (Date.next opened) in
             chk "D4 the 'last two billing cycles' start agrees with 1026.53(b)(1)(i) and comment 53(b)-2"
               (Date.compare (Date.next l.last_two_from) w' = 0 || Date.compare (Date.next l.last_two_from) w = 0)
               (fun () -> Printf.sprintf "lot %d ends %s: engine window from %s, law reading %s" i (ds l.ends_on) (ds (Date.next l.last_two_from)) (ds w))
           | None -> ())
        end;
        (* deferred bookkeeping *)
        if not (is_normal st0 && is_normal s1) && Date.compare today l.ends_on <= 0 then Hashtbl.replace lot_nonnormal i ();
        if p1.amount = 0 && Date.compare today l.ends_on <= 0 && not (Hashtbl.mem lot_zero_on i) then Hashtbl.replace lot_zero_on i today;
        if Date.compare today l.ends_on = 0 then Hashtbl.replace lot_built_end i (l.built, p1.amount)
      | Some l ->
        if Date.compare l.bought_on today = 0 then begin
          match plan_months t l with
          | Some mo -> let want = add_months l.bought_on mo in
            chk "PR1 a promotional/transfer rate lasts its months from the transaction (>= 6, 1026.55(b)(1))" (near l.ends_on want && mo >= 6)
              (fun () -> Printf.sprintf "lot %d bought %s ends %s, expected about %s" i (ds l.bought_on) (ds l.ends_on) (ds want))
          | None -> ()
        end
      | None -> ()) s1.parts;
    (* the engine's rate today vs the legal rate (promotional rates never ended early: 1026.55(b)(1),(b)(4)) *)
    if not off then List.iteri (fun i (p : part) ->
      let er = Rules.rate_of t s1 i in
      let lr = legal_rate t ~opened ~penalty:(is_penalty s1) i p s1.today in
      let deferred_running = match p.lot with Some l -> l.deferred | None -> false in
      if not deferred_running then
        chk "R1 the rate on each balance is never above its disclosed rate (offer, after-rate, penalty only after 60 days late)" (er <= lr +. 1e-9)
          (fun () -> Printf.sprintf "%s part %d rate %.2f, legal %.2f (stage %s)" (ds s1.today) i er lr (match s1.stage with Normal -> "normal" | Notice_given _ -> "notice" | Penalty _ -> "penalty"))) s1.parts;
    (* interest rows by part *)
    List.iter (fun (r : Row.t) -> if r.what = Interest then begin
      let i = Option.value r.part ~default:0 in
      Hashtbl.replace lot_charged i ((try Hashtbl.find lot_charged i with Not_found -> 0) + r.amount) end) rows;
    period_rows := !period_rows @ rows;
    (* expected cleared deferred lots *)
    expect_cleared := List.filter (fun (dd, idx) ->
      if Date.compare dd today = 0 then begin
        List.iter (fun j -> let p = List.nth s1.parts j in
          chk "D5 in its last two cycles, minimum + the deferred balance pays the deferred balance off (1026.53(b)(1)(i))" (p.amount = 0 || not (is_normal s1))
            (fun () -> Printf.sprintf "%s lot %d still owes %s after paying dues+lots (paid rows %s)" (ds today) j (fm p.amount) (String.concat "," (List.map (fun (r : Row.t) -> fm r.amount) paid_rows)))) idx;
        false end else true) !expect_cleared;
    (* ===== 1026.53(a): payment above the minimum goes to the highest rate first ===== *)
    (if t.judged_on = Payment_day && st0.dues = [] && st0.pending = [] && stmt = None && is_normal st0 && is_normal s1
        && List.length paid_rows = 1 && List.length rows = 1 && purchases = [] && List.length st0.parts = List.length s1.parts && not off then begin
      let rank i (p : part) = match p.lot with
        | Some l when l.deferred && not l.ended ->
          (match last_two_start t ~ends_on:l.ends_on with
           | Some w when Date.compare today w >= 0 && Date.compare today l.ends_on <= 0 -> infinity
           | _ -> 0.)
        | _ -> Rules.rate_of t st0 i in
      let parts = List.mapi (fun i (p0 : part) -> (rank i p0, p0.amount - (List.nth s1.parts i).amount, (List.nth s1.parts i).amount)) st0.parts in
      let bad = List.exists (fun (ri, _, endi) -> endi > 0 && List.exists (fun (rj, dj, _) -> ri > rj +. 1e-9 && dj > 0) parts) parts in
      chk "A1 payment above the minimum: highest APR first; deferred balances last except in their last two cycles (1026.53)" (not bad)
        (fun () -> Printf.sprintf "%s pay %s: [%s] (rank, paid to it, left)" (ds today) (fm (List.hd paid_rows).amount)
          (String.concat "; " (List.map (fun (r, dj, e) -> Printf.sprintf "%s %s %s" (if r = infinity then "L2" else Printf.sprintf "%.2f" r) (fm dj) (fm e)) parts)))
    end);
    (* ===== the penalty rate (1026.55(b)(4), 9(g)) ===== *)
    (match st0.stage, s1.stage with
     | Normal, Notice_given start ->
       let late = List.filter (fun l -> l.left > 0 && days_between l.due_on today >= 60) !ledger in
       chk "PEN1 the penalty notice only when a minimum is more than 60 days past its due date (1026.55(b)(4))" (late <> [])
         (fun () -> Printf.sprintf "%s notice given; ledger dues: [%s]" (ds today) (String.concat "; " (List.map (fun l -> Printf.sprintf "due %s left %s" (ds l.due_on) (fm l.left)) !ledger)));
       chk "PEN2 the penalty rate starts at least 45 days after the notice (1026.9(g))" (days_between today start >= 45)
         (fun () -> Printf.sprintf "%s notice, start %s" (ds today) (ds start))
     | Normal, Penalty _ -> chk "PEN2 the penalty rate starts at least 45 days after the notice (1026.9(g))" false (fun () -> Printf.sprintf "%s straight from normal to penalty" (ds today))
     | Notice_given start, Penalty _ ->
       chk "PEN2 the penalty rate starts at least 45 days after the notice (1026.9(g))" (Date.compare (Date.next today) start >= 0)
         (fun () -> Printf.sprintf "%s penalty from %s" (ds today) (ds start));
       pen_start := Some (Date.next today); streak := 0; streak_alive := true; six_at := None
     | Penalty _, (Normal | Notice_given _) ->
       if !six_at <> None then chk "PEN3 six on-time minimums after the increase bring the rate back by the next cycle (1026.55(b)(4)(ii))" true (fun () -> "");
       chk "PEN4 the penalty rate ends only after six on-time minimums or a review at least six months in (1026.55(b)(4)(ii), 59)"
         (!six_at <> None || (match !pen_start with Some ps -> days_between ps today >= 170 | None -> true))
         (fun () -> Printf.sprintf "%s penalty ended after %d days with %d on-time minimums" (ds today) (match !pen_start with Some ps -> days_between ps today | None -> -1) !streak);
       pen_start := None; six_at := None
     | _ -> ());
    (* the six on-time minimums after the increase: the rate must come down (1026.55(b)(4)(ii)) *)
    (match !pen_start with
     | Some ps when is_penalty s1 ->
       List.iter (fun l -> if Date.compare l.deadline today = 0 && Date.compare l.due_on ps > 0 && !streak_alive then begin
         if l.left = 0 then (incr streak; if !streak = 6 then six_at := Some l.due_on) else streak_alive := false end) !ledger;
       (match !six_at with
        | Some d6 -> note "PEN3 six on-time minimums after the increase bring the rate back by the next cycle (1026.55(b)(4)(ii))";
          if days_between d6 today = 40 then
            chk "PEN3 six on-time minimums after the increase bring the rate back by the next cycle (1026.55(b)(4)(ii))" false
              (fun () -> Printf.sprintf "%s still penalty 40 days after the 6th on-time minimum (due %s), penalty since %s" (ds today) (ds d6) (ds ps))
        | None -> ())
     | _ -> ());
    (* ===== charge-off (FFIEC policy) ===== *)
    (match st0.charged_off, s1.charged_off with
     | None, Some cd ->
       let old = List.filter (fun l -> l.left > 0 && days_between l.due_on cd >= 180) !ledger in
       chk "CO1 charge-off only when an amount due is 180 days past its due date, at that month's end" (old <> [] && Date.compare cd (last_of_month cd) = 0)
         (fun () -> Printf.sprintf "charged off %s; ledger: [%s]" (ds cd) (String.concat "; " (List.map (fun l -> Printf.sprintf "due %s left %s" (ds l.due_on) (fm l.left)) !ledger)));
       if old <> [] then begin
         let oldest = List.hd old in
         chk "CO3 charge-off by the end of the month the oldest amount reaches 180 days (not later)"
           (Date.compare cd (last_of_month (add_days oldest.due_on 180)) <= 0)
           (fun () -> Printf.sprintf "charged off %s; oldest unpaid due %s (180 days: %s)" (ds cd) (ds oldest.due_on) (ds (add_days oldest.due_on 180)))
       end
     | None, None when not !co_must_flagged ->
       (match List.find_opt (fun l -> l.left > 0) !ledger with
        | Some l when Date.compare today (last_of_month (add_days l.due_on 180)) > 0 ->
          co_must_flagged := true;
          chk "CO3 charge-off by the end of the month the oldest amount reaches 180 days (not later)" false
            (fun () -> Printf.sprintf "%s not charged off; due %s still owes %s" (ds today) (ds l.due_on) (fm l.left))
        | _ -> ())
     | _ -> ());
    (* ===== statements ===== *)
    (match stmt with
     | None -> ()
     | Some st ->
       let prev = match !stmts with p :: _ -> Some p | [] -> None in
       stmts := st :: !stmts;
       let mine_rows = List.filter (fun (r : Row.t) -> Date.compare r.on_ st.closed_on <= 0) !period_rows in
       let pr w = sum_rows (List.filter (fun (r : Row.t) -> r.what = w) mine_rows) in
       Hashtbl.reset per_int;
       List.iter (fun (r : Row.t) -> if r.what = Interest then let i = Option.value r.part ~default:0 in
         Hashtbl.replace per_int i ((try Hashtbl.find per_int i with Not_found -> 0) + r.amount)) mine_rows;
       if !owed_nothing then
         chk "Z1 a cycle in which nothing was owed on any day (and nothing held) has $0 interest, not even a minimum charge" (st.interest = 0)
           (fun () -> Printf.sprintf "%s interest %s on a cycle that owed nothing" (ds st.closed_on) (fm st.interest));
       chk "S1 closing = opening + purchases - payments + interest + fees, and each total = its rows"
         (st.closing = st.opening + st.purchases - st.payments + st.interest + st.late_fees + st.annual_fees + st.transaction_fees
          && st.purchases = pr Borrowed && st.payments = pr Paid && st.interest = pr Interest && st.late_fees = pr Late_fee
          && st.annual_fees = pr Annual_fee && st.transaction_fees = pr Transaction_fee
          && st.closing = st0.balance + List.fold_left (fun a (r : Row.t) -> if Date.compare r.on_ today <= 0 then a + signed r else a) 0 rows)
         (fun () -> Printf.sprintf "%s stmt open %s purch %s pay %s int %s fees %s/%s/%s close %s; rows purch %s pay %s int %s late %s annual %s txn %s; balance %s"
           (ds st.closed_on) (fm st.opening) (fm st.purchases) (fm st.payments) (fm st.interest) (fm st.late_fees) (fm st.annual_fees) (fm st.transaction_fees) (fm st.closing)
           (fm (pr Borrowed)) (fm (pr Paid)) (fm (pr Interest)) (fm (pr Late_fee)) (fm (pr Annual_fee)) (fm (pr Transaction_fee)) (fm s1.balance));
       (match prev with
        | Some p ->
          chk "S2 each statement opens at the last one's closing, the next day" (st.opening = p.closing && Date.compare st.from_ (Date.next p.closed_on) = 0)
            (fun () -> Printf.sprintf "%s opens %s from %s; previous closed %s on %s" (ds st.closed_on) (fm st.opening) (ds st.from_) (fm p.closing) (ds p.closed_on));
          let len = days_between st.from_ st.closed_on + 1 in
          chk "S3 billing cycles are regular: 27-35 days (1026.2(a)(4), comment 2(a)(4)-3: within 4 days)" (len >= 26 && len <= 35)
            (fun () -> Printf.sprintf "%s cycle of %d days" (ds st.closed_on) len)
        | None -> ());
       chk "S4 due date >= 21 days after the statement (1026.5(b)(2)(ii)) and the same day every month (1026.7(b)(11))"
         (days_between st.closed_on st.due >= 21 && st.due.Date.day = day_in st.due.Date.year st.due.Date.month t.due_day)
         (fun () -> Printf.sprintf "closed %s due %s" (ds st.closed_on) (ds st.due));
       chk "S5 statements close on the card's statement date" (List.exists (fun c -> Date.compare c st.closed_on = 0) (closes_around t st.closed_on))
         (fun () -> Printf.sprintf "closed %s, not a statement date of the rule" (ds st.closed_on));
       (let same = List.filter (fun (x : statement) -> x.closed_on.Date.year = st.closed_on.Date.year) !stmts in
        let fees (x : statement) = x.late_fees + x.annual_fees + x.transaction_fees in
        chk "S7 year-to-date interest and fees = the sums over this calendar year's statements, this one included (1026.7(b)(6))"
          (st.interest_year = List.fold_left (fun a (x : statement) -> a + x.interest) 0 same && st.fees_year = List.fold_left (fun a x -> a + fees x) 0 same)
          (fun () -> Printf.sprintf "%s year interest %s fees %s" (ds st.closed_on) (fm st.interest_year) (fm st.fees_year)));
       (* the balance subject to each rate explains the interest: sum of balance x rate x days = interest (1026.7(b)(5)),
          within rounding; skipped with a minimum interest charge or deferred balances (held interest from earlier periods) *)
       if t.Terms.minimum_interest = 0 && List.for_all (fun (p : part) -> match p.lot with Some l -> not l.deferred | None -> true) st0.parts then begin
         let days = days_between st.from_ st.closed_on + 1 and basis = float_of_int (days_in_year t.day_basis) in
         let rows = List.concat_map (fun (p : statement_part) -> p.part_subject) st.parts in
         let est = List.fold_left (fun a (r, b) -> a +. float_of_int b *. r /. 100. /. basis *. float_of_int days) 0. rows in
         let tol = 0.01 *. float_of_int st.interest +. 1. +. float_of_int (List.length rows) *. float_of_int days *. 0.5 *. 0.3 /. basis in
         chk "S8 balance subject to each rate x rate x days = the statement's interest (within rounding)" (Float.abs (est -. float_of_int st.interest) <= tol)
           (fun () -> Printf.sprintf "%s interest %s, from the balances subject %.2f (%s)" (ds st.closed_on) (fm st.interest) (est /. 100.)
             (String.concat ", " (List.map (fun (r, b) -> Printf.sprintf "%.2f%% %s" r (fm b)) rows)))
       end;
       (* minimum *)
       chk "M1 0 <= minimum <= what is owed" (st.minimum >= 0 && st.minimum <= max 0 st.closing)
         (fun () -> Printf.sprintf "%s minimum %s closing %s" (ds st.closed_on) (fm st.minimum) (fm st.closing));
       if st.closing > 0 then
         chk "M2 a statement that owes money requires a payment (minimum > 0)" (st.minimum > 0)
           (fun () -> Printf.sprintf "%s closing %s minimum %s" (ds st.closed_on) (fm st.closing) (fm st.minimum));
       if st.closing > 0 && List.for_all (fun (p : part) -> match p.lot with Some l -> not l.deferred | None -> true) s1.parts then begin
         (* the late fee still owed, from the day's rows: a payment can only pay a fee already charged, so at least the late
            fees less the payments made on or after the first late fee's day are still owed *)
         let lates = List.filter (fun (r : Row.t) -> r.what = Late_fee) mine_rows in
         let late_owed = match lates with
           | [] -> 0
           | r0 :: rest ->
             let first = List.fold_left (fun d (r : Row.t) -> if Date.compare r.on_ d < 0 then r.on_ else d) r0.on_ rest in
             max 0 (sum_rows lates - sum_rows (List.filter (fun (r : Row.t) -> r.what = Paid && Date.compare r.on_ first >= 0) mine_rows)) in
         let ifees = st.interest + late_owed in
         chk "M3 minimum >= min(closing, interest + late fee still owed) (both added in full; a fee already paid is not added again; the annual and transaction fees count through the percent)" (st.minimum >= min st.closing ifees)
           (fun () -> Printf.sprintf "%s closing %s interest %s late %s annual %s minimum %s" (ds st.closed_on) (fm st.closing) (fm st.interest) (fm st.late_fees) (fm st.annual_fees) (fm st.minimum))
       end;
       (* past due vs my ledger *)
       let my_past = List.fold_left (fun a l -> if Date.compare l.due_on st.closed_on < 0 then a + l.left else a) 0 !ledger in
       chk "M4 past due on the statement = unpaid earlier minimums whose due date passed (independent ledger)" (st.past_due = my_past)
         (fun () -> Printf.sprintf "%s past_due %s, ledger %s" (ds st.closed_on) (fm st.past_due) (fm my_past));
       let newpart = st.minimum - st.past_due in
       ledger := List.filter (fun l -> l.left > 0 || Date.compare l.deadline today >= 0 || (match !pen_start with Some _ -> true | None -> false) && days_between l.due_on today < 400) !ledger
                 @ [ { closed = st.closed_on; due_on = st.due; deadline = next_business_day st.due; stmt_min = st.minimum; left = max 0 newpart; missed = false; judged = false; zero = newpart <= 0 } ];
       (* interest per part vs the bound: only money owed, only days in this cycle, only at the legal rate *)
       let rmax = List.fold_left Float.max (match t.penalty_rate with Some p -> p | None -> 0.)
           (List.map (fun (b : balance_rule) -> b.rate) t.balances @ List.map (fun (x : deferred_plan) -> x.d_rate) t.deferred
            @ List.map (fun (x : promo_plan) -> Float.max x.p_rate x.p_after_rate) t.promo @ List.map (fun (x : transfer_plan) -> Float.max x.t_rate x.t_after_rate) t.transfer_offer) in
       let cf = exp (rmax /. 100. *. 40. /. basis) in
       chk "S6 the statement shows every balance" (List.length st.parts = List.length s1.parts)
         (fun () -> Printf.sprintf "%s %d statement parts, %d balances" (ds st.closed_on) (List.length st.parts) (List.length s1.parts));
       List.iteri (fun i (sp : statement_part) ->
         let rows_i = try Hashtbl.find per_int i with Not_found -> 0 in
         chk "S7 each balance's interest on the statement = its interest rows" (sp.part_interest = rows_i)
           (fun () -> Printf.sprintf "%s part %d statement interest %s rows %s" (ds st.closed_on) i (fm sp.part_interest) (fm rows_i));
         let held = get held_at_start i in
         let b = (get bound i +. get prev_last i) *. cf +. held *. cf +. 2. +. (if i = 0 then float t.minimum_interest else 0.) in
         chk "I2 interest on a balance <= its daily balances x legal rate this cycle (+ deferred interest held before), 1026.54(a)(1)(i), 55"
           (float sp.part_interest <= b)
           (fun () -> Printf.sprintf "%s part %d interest %s > bound %.2f (rate-days %.2f, held before %.2f)" (ds st.closed_on) i (fm sp.part_interest) b (get bound i) held)) st.parts;
       (* reset the period *)
       period_rows := List.filter (fun (r : Row.t) -> Date.compare r.on_ st.closed_on > 0) !period_rows;
       owed_nothing := s1.balance <= 0 && s1.accrued = 0. && List.for_all (fun (p : part) -> match p.lot with Some l -> l.built = 0. | None -> true) s1.parts && s1.window = None;
       Hashtbl.reset bound;
       Hashtbl.reset held_at_start;
       List.iteri (fun i (p : part) -> match p.lot with Some l -> Hashtbl.replace held_at_start i l.built | None -> ()) s1.parts;
       (* the payer reacts to the new statement *)
       incr nstmt;
       if rbool rng 0.25 then payer := rpick rng [ Full; Minimum; Late; Nothing; Partial; Wild; Full; Minimum ];
       (match story with
        | `Pen_then_good k -> payer := if !nstmt <= k then Nothing else Minimum
        | `Stop k -> if !nstmt > k then payer := Nothing
        | `Random -> ());
       if clean then payer := Full;
       let rclock () = match story with `Pen_then_good _ -> Option.get (Result.to_option (Clock.make ~hour:(rint rng 6 16) ~minute:0)) | _ -> rclock () in
       let due = st.due in
       let span = max 1 (days_between st.closed_on due) in
       let on_time () = add_days st.closed_on (rint rng 1 span) in
       (match !payer with
        | Full -> if st.closing > 0 then scheduled := (on_time (), st.closing, (if clean then Option.get (Result.to_option (Clock.make ~hour:(rint rng 6 16) ~minute:0)) else rclock ())) :: !scheduled
        | Minimum -> if st.minimum > 0 then scheduled := (on_time (), st.minimum, rclock ()) :: !scheduled
        | Late -> if st.minimum > 0 then scheduled := (add_days due (rint rng 1 90), st.minimum, rclock ()) :: !scheduled
        | Nothing -> ()
        | Partial -> if st.minimum > 1 then scheduled := (on_time (), rint rng 1 (st.minimum - 1), rclock ()) :: !scheduled
        | Wild -> if st.closing > 0 then scheduled := (add_days st.closed_on (rint rng 1 60), rint rng 1 (st.closing + 5000), rclock ()) :: !scheduled));
    (* ===== deferred lots after their end date ===== *)
    List.iteri (fun i (p : part) -> match p.lot with
      | Some l when l.deferred && Date.compare today (add_days l.ends_on 45) = 0 ->
        let charged = try Hashtbl.find lot_charged i with Not_found -> 0 in
        let normal = not (Hashtbl.mem lot_nonnormal i) in
        (match Hashtbl.find_opt lot_zero_on i with
         | Some z when normal ->
           chk "D6 a deferred balance paid to $0 by its end date is charged no interest (comment 55(b)(1)-3)" (charged = 0 && l.built = 0.)
             (fun () -> Printf.sprintf "lot %d bought %s ends %s, $0 on %s; charged %s, still held %.4f" i (ds l.bought_on) (ds l.ends_on) (ds z) (fm charged) l.built)
         | Some _ -> note "D6b deferred balance paid to $0 before a penalty: held interest dropped"
         | None when normal ->
           (match Hashtbl.find_opt lot_built_end i with
            | Some (b, amt) when amt > 0 ->
              chk "D7 a deferred balance not paid by its end date is charged its held interest (no more, no less)" (float charged >= b -. 2.)
                (fun () -> Printf.sprintf "lot %d ends %s owing %s, held %.2f, charged %s" i (ds l.ends_on) (fm amt) b (fm charged))
            | _ -> ())
         | None -> ())
      | _ -> ()) s1.parts;
    (* ===== clean card: paying every statement in full by its due date means no interest at all ===== *)
    if clean then
      (* only balances that have a grace period are protected; plan balances never get one (a fixed choice) *)
      chk "G1 pay every statement in full by its due date: never any interest on a balance that has a grace period (1026.54)"
        (List.for_all (fun (r : Row.t) -> match r.what, r.part with Interest, Some i -> not (Rules.rule t st0 i).grace | Interest, None -> false | _ -> true) rows)
        (fun () -> Printf.sprintf "%s interest so far %s (rows today: %s)" (ds today) (fm s1.interest_so_far)
          (String.concat ", " (List.map (fun (r : Row.t) -> Printf.sprintf "%s %s part %s" (match r.what with Interest -> "int" | Paid -> "paid" | Borrowed -> "borrow" | _ -> "fee") (fm r.amount) (match r.part with Some p -> string_of_int p | None -> "-")) rows)));
    (* ===== the engine's dues vs my ledger ===== *)
    let cnt = ref (List.fold_left ( + ) 0 after) in
    if not off && s1.charged_off = None then List.iter (fun l -> let x = min l.left !cnt in l.left <- l.left - x; cnt := !cnt - x) !ledger;
    if not off then begin
      let mine = List.fold_left (fun a l -> a + l.left) 0 !ledger and eng = List.fold_left (fun a (x : due) -> a + x.left) 0 s1.dues in
      chk "M5 amounts due (engine) = independent ledger of minimums less payments, oldest first" (mine = eng)
        (fun () -> Printf.sprintf "%s engine dues %s [%s], ledger %s [%s]; balance %s" (ds s1.today) (fm eng) (String.concat "; " (List.map (fun (x : due) -> Printf.sprintf "due %s left %s" (ds x.due_on) (fm x.left)) s1.dues)) (fm mine)
          (String.concat "; " (List.map (fun l -> Printf.sprintf "due %s left %s" (ds l.due_on) (fm l.left)) !ledger)) (fm s1.balance))
    end
  done with Exit -> ());
  ()

let () =
  let seed = if Array.length Sys.argv > 1 then int_of_string Sys.argv.(1) else 1 in
  let n = if Array.length Sys.argv > 2 then int_of_string Sys.argv.(2) else 80 in
  let single = Array.length Sys.argv > 3 in
  let t0 = Sys.time () in
  for k = 0 to n - 1 do
    let cs = if single then seed else seed * 100000 + k in
    (try run_card ~verbose:single cs with
     | Engine_bug w -> chk "E1 the engine never raises Engine_bug" false (fun () -> Printf.sprintf "card_seed=%d Engine_bug %s" cs w)
     | e -> chk "E2 the engine never raises an exception" false (fun () -> Printf.sprintf "card_seed=%d %s" cs (Printexc.to_string e)))
  done;
  Printf.printf "\n%-120s %9s %9s\n" "property" "checked" "violated";
  List.iter (fun nm -> let (c, v) = Hashtbl.find counts nm in Printf.printf "%-120s %9d %9d\n" nm !c !v) (List.sort compare !names);
  let v = List.fold_left (fun a nm -> a + !(snd (Hashtbl.find counts nm))) 0 !names in
  Printf.printf "\n%d cards, seed %d, %.1fs\n" n seed (Sys.time () -. t0);
  Printf.printf "properties: %d rules over %d cards, %d violations\n" (List.length !names) n v;
  if v > 0 then exit 1
