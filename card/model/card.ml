(* ============================================================================================================
   CARD (layer 1): what exists, and the makers that check it.
   Every type that carries values is private: it can be read anywhere but built only through its maker, which refuses
   invalid values with a list of problems. The invariants (invariants.ml) are a second check over a whole run, for
   what one value alone can't show.
   Level 0: a limit, one yearly rate, interest every day, borrow up to what's available, pay any amount (extra is a credit).
   Level 1, step 1: the card has dates. A statement closes once a month, the interest built up since the last one is
   charged on it as one row, and each statement has a due date.
   Level 1, step 2: each statement has a minimum payment. Payments made after it closes count toward it, oldest amount due
   first; what is left after the deadline is past due and is added to the next minimum. A payment counts on the day it is
   made if made before the card's cut-off (not earlier than 5 p.m.), otherwise the next day; the deadline is the due date,
   or the next business day when the due date isn't one.
   Level 1, step 3: fees. A late fee the day after a deadline that passed with part of the minimum unpaid (first or repeat
   within the next six statement periods; never more than the safe harbor or that statement's minimum), and an annual fee
   on the opening day and each anniversary. Fees are added to the balance and cleared first by payments.
   Level 1, step 4: the penalty rate. When a minimum is more than 60 days past its due date, notice is given and the
   penalty rate starts 45 days later. It returns to normal from the next statement period after six consecutive on-time
   minimums, or (by default from the next statement period) after a six-monthly review that finds no minimum more than 60 days late since the last one.
   Charge-off is the next step (README.md).
   Files: calendar.ml -> card.ml (what exists) -> rules.ml (how things happen) -> invariants.ml (what must always hold).
   Default values live in the makers (optional arguments) and are explained in DEFAULTS.md.
   ============================================================================================================ *)

open Calendar

type money = int          (* cents. Amounts that move are > 0; the row says which way *)
type percent = float      (* 24.99 means 24.99 % a year *)

(* Days in the year used to turn the yearly rate into a daily one (CFPB: APR divided by "either 360 or 365"). *)
type day_basis = Days_360 | Days_365
let days_in_year = function Days_360 -> 360 | Days_365 -> 365

(* Whether interest earns interest (CFPB, "Credit card contract definitions"). *)
type compounding = Compounded_daily | Not_compounded

(* When the statement closes. Issuers differ (DEFAULTS.md):
   Days_before_due n   n days before each due date; the due date is fixed, the statement date moves with month lengths.
   Fixed_day d         the same day every month; the gap to the due date then changes, so the maker checks every month.
   A fixed day moved off weekends and holidays needs a holiday calendar: timing layer. *)
type statement_rule = Days_before_due of int | Fixed_day of day_of_month

(* Days from the statement closing in month m (year y) to the next due day: fixed-day cards only. *)
let fixed_gap y m ~statement_day ~due_day =
  let s = day_in y m statement_day and d_same = day_in y m due_day in
  if d_same > s then d_same - s
  else let y', m' = if m = Dec then (y + 1, Jan) else (y, month_of_number (month_number m + 1)) in
    days_in y m - s + day_in y' m' due_day

(* ---------- minimum payment rule (DEFAULTS.md, "Level 1, step 2") ----------
   minimum = past due + the larger of (floor, percent x base + this statement's interest [+ fees]), rounded (issuer settings).
   Separately, a check that always holds (not a setting): what is due is never more than what is owed, so the minimum is never
   more than the closing balance and is 0 when it closes at 0 or in credit (Statement and State makers). Fees join in step 3. *)
type percent_base = Whole_balance          (* Citi: the closing balance, so this statement's interest is counted twice *)
                  | Without_new_charges    (* Bank of America: the balance without this statement's interest and late fee *)
(* This statement's interest and late fee are always added in full; every other fee (annual, transaction) stays in the balance
   and counts through the percent (Bank of America: "your New Balance Total except for any new interest charges and any new
   Late Fee", plus those two; Citi: 1% of the whole balance "plus any billed interest or minimum interest charge, plus any late
   fee"; decided 9 Dec, was: the annual fee also added in full, by a switch with no source). *)
(* Rounding: every amount is in cents, and the minimum is rounded once, to the cent (Chase states no rounding; decided 9 Dec:
   to the cent everywhere; was: a setting, default up to the dollar, which no agreement we read does). *)
type minimum_rule = { floor : money; percent : percent; base : percent_base; add_over_limit : bool }
let default_minimum = { floor = 3500; percent = 1.; base = Without_new_charges; add_over_limit = false }

(* ---------- fees (DEFAULTS.md, "Level 1, step 3") ----------
   Late fee safe harbor (12 CFR 1026.52(b)(1)(ii)): the most an issuer may charge without justifying its costs; adjusted
   yearly by the CFPB. The 2024 $8 rule was vacated 15 Apr 2025; the last confirmed figures are $30 first, $41 for a repeat
   within the next six statement periods (to recheck for 2026). The card's maker refuses a late fee above them.
   First-year fees (12 CFR 1026.52(a)): fees other than penalty fees in the first year may not exceed 25 % of the credit
   limit; in this engine the annual fee is the only such fee, so the maker refuses an annual fee above 25 % of the limit. *)
let safe_harbor_first = 3000
let safe_harbor_repeat = 4100

(* ---------- penalty rate (DEFAULTS.md, "Level 1, step 4") ----------
   12 CFR 1026.55(b)(4): the rate on money already owed may rise only when a minimum is not received within 60 days after
   its due date, after 45 days' notice (1026.9(g)); it must come back down after six consecutive on-time minimums, counted
   from the first one due after the increase (1026.55(b)(4)(ii)). If one of the six is missed the law no longer requires
   it. The issuer must also review the increase at least every six months (1026.59) and lower it "as appropriate" within
   45 days (when, within the 45 days, is a setting: review_return); the outcome of a review is the issuer's judgment, so the engine assumes one rule (DEFAULTS.md): a review lowers
   the rate if no minimum went more than 60 days late since the last review. *)

(* The card's rate stage: always exactly one.
   Penalty: since           the day the penalty rate started
            on_time         on-time minimums in a row since then (0-5)
            streak_alive    false once one of those minimums was missed (the six-payment path is then closed)
            next_review     the next six-monthly review
            clean           no minimum more than 60 days late since the last review
            lower_on        the day the rate goes back to normal, once decided *)
type penalty = { since : date; on_time : int; streak_alive : bool; next_review : date; clean : bool; lower_on : date option }
(* When the rate comes back down after a clean review (1026.59(b)(2): no later than 45 days after the review). The law
   sets only the latest day; the day itself is the issuer's choice. Default: from the next statement period, so one
   statement period has one rate (DEFAULTS.md). *)
type review_return =
  | Next_statement_period
  | Days_after_review of int                                 (* 0-45 *)

(* Grace period (level 2; DEFAULTS.md): the law doesn't require one (12 CFR 1026.54 limits how interest is charged when
   it is lost). With one, a statement paid in full by its due date means its purchases are charged no interest. Lost by
   not paying a statement in full; back after this many statements in a row paid in full (issuer: Discover 1, Capital One
   and Citi's Home Depot card 2). *)
type grace_rule =
  | No_grace_period
  | Grace_period of int                                      (* statements paid in full to get it back: 1 or 2 *)

type rate_stage =
  | Normal
  | Notice_given of date                                     (* the penalty rate starts on this day *)
  | Penalty of penalty

(* ---------- a time of day ----------
   The engine moves one day at a time; a time of day only decides which day a payment counts on (before or after the
   card's cut-off). Minutes are enough. All times are in the issuer's time zone (time zones: timing layer). *)
type clock_problem = Time_outside_the_day
module Clock : sig
  type t = private { hour : int; minute : int }
  val make : hour:int -> minute:int -> (t, clock_problem list) result
end = struct
  type t = { hour : int; minute : int }
  let make ~hour ~minute = if hour < 0 || hour > 23 || minute < 0 || minute > 59 then Error [ Time_outside_the_day ] else Ok { hour; minute }
end
type clock = Clock.t
let clock_minutes (c : clock) = c.Clock.hour * 60 + c.Clock.minute
let five_pm = match Clock.make ~hour:17 ~minute:0 with Ok c -> c | Error _ -> assert false
let noon = match Clock.make ~hour:12 ~minute:0 with Ok c -> c | Error _ -> assert false

(* ---------- balances (level 3) ----------
   A card can carry several balances, each with its own rate; they share the card's limit, statement, due date and
   minimum. A balance's rules: its name, its rate, whether it gets the grace period, and an optional cap (at most this
   much of the limit may sit in it; Citi: "Part of this credit limit may be available for Cash Advances").
   Which balance a transaction goes into is decided by how the card is used, not by the person (Borrow_in). *)
(* A fee on each transaction into a balance (a cash advance, a transfer): the greater of a flat amount and a percent of the
   transaction, added on top of it into the same balance (Chase, Citi: "$10 or 5% ... whichever is greater"; Citi: "We add a
   Cash Advance fee to the Cash Advance balance"). *)
(* into_first: the fee goes into the first balance (A) instead of the transaction's own (Citi puts transfer fees "to the
   Purchase balance"); default the same balance (Capital One; Citi for cash advances). *)
type transaction_fee = { flat : money; percent_of : percent; into_first : bool }
(* A promotional rate (level 4): this rate for this many months from the card's opening, then the balance's own rate. The
   law: at least 6 months (12 CFR 1026.55(b)(1)); ended early only by the 60-day penalty (55(b)(4)). *)
type offer = { offer_rate : percent; months : int }
(* penalty: the 60-day penalty rate applies to this balance (default yes: Chase and Citi apply it "to all existing balances";
   the law allows it, 55(b)(4), but doesn't require it on every balance). *)
(* min_percent: this balance's percent in the minimum (each balance its own; a store card's plans differ, Comenity;
   general-purpose cards use one percent for all, which is every balance at the same value). Default 1 %. *)
type balance_rule = { name : string; rate : percent; grace : bool; cap : money option; fee : transaction_fee option;
                      penalty : bool; offer : offer option; min_percent : percent }

(* Where the part of a payment that meets the minimum goes (the law leaves it to the issuer, comment 53-1): lowest rate
   first (default: Chase, Citi, Capital One), in proportion to what each owes, or highest rate first (like the excess). *)
type minimum_to = Lowest_rate_first | In_proportion | Highest_rate_first
(* Which balances a payment is judged on (comment 53-2): as on the day it is credited (default: Citi, Discover), or the last
   statement's balances first, then new transactions (Chase). *)
type judged_on = Payment_day | Statement_first
(* Balances at the same rate share a payment (the minimum part and the excess): in proportion to what each owes (default),
   or the soonest end date first (an offer's end), balances with no end date last. The law leaves it to the issuer
   (comment 53-4); no agreement found says either, so both are our options. *)
type equal_rates = Share_in_proportion | Soonest_end_first
(* Deferred interest (level 4): each purchase made under the plan is its own balance, D1, D2, ..., ending d_months after its
   purchase day (at least 6, 12 CFR 1026.55(b)(1)). Interest builds daily at balance A's own rate and is held; paid to $0
   by the end date it is dropped, otherwise it is all charged (comment 55(b)(1)-3). d_min_percent: its percent in the
   minimum (a store card's plan formula; Comenity 1 % or 3.5 %); default 1 %. *)
(* d_rate: the rate its interest builds at (default A's: Citi, "at the APR for regular purchases"); d_penalty: the 60-day
   penalty rate applies to it (default yes). *)
type deferred_plan = { d_months : int; d_min_percent : percent; d_rate : percent; d_penalty : bool }
(* A promotional purchase plan (level 4): each purchase under it is its own balance, P1, P2, ..., at p_rate for p_months from
   its purchase day (at least 6, 12 CFR 1026.55(b)(1)), then at p_after_rate (disclosed in advance, 55(b)(1)(i); default A's
   rate). Nothing is held or charged back. p_min_percent: its percent in the minimum (above 0 %); p_penalty: the penalty rate
   applies to it (default yes). Citi calls these "reduced rate credit plans"; Comenity "waived interest" plans. *)
type promo_plan = { p_months : int; p_rate : percent; p_after_rate : percent; p_min_percent : percent; p_penalty : bool }
(* A balance transfer offer (level 4): each transfer made under it is its own balance, T1, T2, ..., at t_rate for t_months
   from the transfer day (at least 6, 1026.55(b)(1)), then at t_after_rate; a fee on each transfer (the greater of a flat
   amount and a percent; Chase and Citi: "$5 or 5%"), into the transfer's own balance by default (Citi) or into A.
   Otherwise the same rules as a promotional purchase. t_months = None: no offer (decided 9 Dec): each transfer is still its
   own transfer balance, but at t_after_rate (the card's transfer rate) from the transfer day, with no end date: an ordinary
   balance from the start (no grace, in the floor and the grace amount); t_rate is not used. *)
type transfer_plan = { t_months : int option; t_rate : percent; t_after_rate : percent; t_min_percent : percent; t_penalty : bool; t_fee : transaction_fee }
(* Where a running deferred balance ranks for the part of a payment that meets the minimum (the law leaves the minimum to
   the issuer, comment 53-1): at 0 %, as the law ranks it for the excess (comment 53-4; default), or at its own rate. *)
type deferred_rank = Deferred_at_zero | Deferred_at_its_rate

(* ---------- terms ---------- *)
type terms_problem =
  | Limit_not_above_zero                (* a card with nothing to borrow isn't a credit card *)
  | Rate_below_zero                     (* no upper limit: there is no general federal cap (CRS IF12861, Mar 2026) *)
  | Gap_under_21_days of int            (* 12 CFR 1026.5(b)(2)(ii): the statement at least 21 days before the due date *)
  | Due_under_21_days_after_statement of { in_month : month; days : int }
  | Minimum_interest_below_zero
  | Credit_cap_below_zero
  | Minimum_floor_below_zero
  | Cutoff_before_5pm                   (* 12 CFR 1026.10(b)(2)(ii): a cut-off for payments may not be earlier than 5 p.m. *)
  | Fee_below_zero
  | Late_fee_above_safe_harbor          (* 12 CFR 1026.52(b)(1)(ii) *)
  | Annual_fee_above_quarter_of_limit   (* 12 CFR 1026.52(a) *)
  | Penalty_rate_below_rate             (* a penalty rate lower than the normal rate isn't a penalty *)
  | Review_return_outside_0_to_45_days  (* 12 CFR 1026.59(b)(2) *)
  | Grace_regain_not_1_or_2
  | Grace_deadline_after_next_statement of date               (* a due date whose deadline is after the next statement
                                                                 closes: the engine settles each statement's grace before
                                                                 the next one (real cards: always so) *)
  | Minimum_percent_outside_0_to_100
  | Balance_cap_below_zero
  | Transaction_fee_below_zero
  | Offer_shorter_than_6_months           (* 12 CFR 1026.55(b)(1) *)
  | Offer_rate_below_zero
  | Deferred_shorter_than_6_months      (* 12 CFR 1026.55(b)(1) *)
  | Promo_shorter_than_6_months         (* 12 CFR 1026.55(b)(1) *)

(* The card's terms: fixed when the card is opened.
   due_day           the same date every month (12 CFR 1026.7(b)(11); comment 7(b)(11)-6: a numbered day or the last day).
   minimum_interest  if any interest is charged on a statement, at least this much (an issuer term; Citi: $2). Default 0.
   credit_cap        the largest credit the card will hold: None = no cap (the law sets none, 12 CFR 1026.11);
                     Some 0 = no credit at all; Citi caps it at the credit limit. Default None.
   balances          the card's balances, in order: the first is made from ~rate (with the grace period, no cap), the rest
                     from ~more_balances. rate is the first balance's rate. *)
module Terms : sig
  type t = private { limit : money; rate : percent; day_basis : day_basis; compounding : compounding;
                     due_day : day_of_month; statement_rule : statement_rule; minimum_interest : money; credit_cap : money option;
                     minimum : minimum_rule; cutoff : clock; late_fee_first : money; late_fee_repeat : money; annual_fee : money;
                     penalty_rate : percent option; review_return : review_return; grace : grace_rule;
                     balances : balance_rule list; minimum_to : minimum_to; judged_on : judged_on; equal_rates : equal_rates;
                     deferred : deferred_plan list; deferred_rank : deferred_rank; promo : promo_plan list;
                     transfer_offer : transfer_plan list; plans_left_out_of_grace : bool; floor_ordinary_only : bool }
  val make : ?day_basis:day_basis -> ?compounding:compounding -> ?statement_rule:statement_rule -> ?minimum_interest:money ->
    ?credit_cap:money option -> ?minimum:minimum_rule -> ?cutoff:clock -> ?late_fee_first:money -> ?late_fee_repeat:money ->
    ?annual_fee:money -> ?penalty_rate:percent option -> ?review_return:review_return -> ?grace:grace_rule -> ?more_balances:balance_rule list -> ?minimum_to:minimum_to -> ?judged_on:judged_on -> ?equal_rates:equal_rates -> ?deferred:deferred_plan -> ?more_deferred:deferred_plan list -> ?deferred_rank:deferred_rank -> ?promo:promo_plan -> ?more_promo:promo_plan list -> ?transfer_offer:transfer_plan -> ?more_transfer_offers:transfer_plan list -> ?plans_left_out_of_grace:bool -> ?floor_ordinary_only:bool -> ?first_offer:offer -> limit:money -> rate:percent ->
    due_day:day_of_month -> unit ->
    (t, terms_problem list) result
end = struct
  type t = { limit : money; rate : percent; day_basis : day_basis; compounding : compounding;
             due_day : day_of_month; statement_rule : statement_rule; minimum_interest : money; credit_cap : money option;
             minimum : minimum_rule; cutoff : clock; late_fee_first : money; late_fee_repeat : money; annual_fee : money;
             penalty_rate : percent option; review_return : review_return; grace : grace_rule;
                     balances : balance_rule list; minimum_to : minimum_to; judged_on : judged_on; equal_rates : equal_rates;
                     deferred : deferred_plan list; deferred_rank : deferred_rank; promo : promo_plan list;
                     transfer_offer : transfer_plan list; plans_left_out_of_grace : bool; floor_ordinary_only : bool }
  let make ?(day_basis = Days_360) ?(compounding = Compounded_daily) ?(statement_rule = Days_before_due 25)
      ?(minimum_interest = 0) ?(credit_cap = None) ?(minimum = default_minimum) ?(cutoff = five_pm)
      ?(late_fee_first = safe_harbor_first) ?(late_fee_repeat = safe_harbor_repeat) ?(annual_fee = 0)
      ?penalty_rate ?(review_return = Next_statement_period) ?(grace = Grace_period 1) ?(more_balances = []) ?(minimum_to = Lowest_rate_first) ?(judged_on = Payment_day) ?(equal_rates = Share_in_proportion) ?deferred ?(more_deferred = []) ?(deferred_rank = Deferred_at_zero) ?promo ?(more_promo = []) ?transfer_offer ?(more_transfer_offers = []) ?(plans_left_out_of_grace = true) ?(floor_ordinary_only = true) ?first_offer ~limit ~rate ~due_day () =
    (* several plans of each kind may run side by side (a store card's 6, 12 and 24 months); each lot names its plan *)
    let deferred = Option.to_list deferred @ more_deferred and promo = Option.to_list promo @ more_promo
    and transfer_offer = Option.to_list transfer_offer @ more_transfer_offers in
    let balances = { name = "A"; rate; grace = true; cap = None; fee = None; penalty = true; offer = first_offer; min_percent = minimum.percent } :: more_balances in
    let lowest = List.fold_left (fun a (b : balance_rule) -> Float.min a b.rate) rate balances in
    let highest = List.fold_left (fun a (b : balance_rule) -> Float.max a b.rate) rate balances in
    (* default: 29.99 % (Bankrate: penalty rates are often "a whopping 29.99 percent"); none when the card's own rate is
       already that high *)
    let penalty_rate = match penalty_rate with Some p -> p | None -> if highest < 29.99 then Some 29.99 else None in
    let dates = match statement_rule with
      | Days_before_due n -> if n < 21 then [ Gap_under_21_days n ] else []
      | Fixed_day statement_day ->            (* every month of a leap year and a common year *)
        List.sort_uniq compare (List.concat_map (fun y -> List.filter_map (fun m ->
          let g = fixed_gap y m ~statement_day ~due_day in
          if g < 21 then Some (Due_under_21_days_after_statement { in_month = m; days = g }) else None) all_months) [ 2024; 2025 ]) in
    let ps = (if limit <= 0 then [ Limit_not_above_zero ] else []) @ (if List.exists (fun (b : balance_rule) -> b.rate < 0.) balances || List.exists (fun (d : deferred_plan) -> d.d_rate < 0.) deferred || List.exists (fun (p : promo_plan) -> p.p_rate < 0. || p.p_after_rate < 0.) promo
                 || List.exists (fun (x : transfer_plan) -> x.t_rate < 0. || x.t_after_rate < 0.) transfer_offer then [ Rate_below_zero ] else []) @ dates
             @ (if List.exists (fun (b : balance_rule) -> match b.cap with Some c -> c < 0 | None -> false) balances then [ Balance_cap_below_zero ] else [])
             @ (if List.exists (fun (b : balance_rule) -> match b.fee with Some f -> f.flat < 0 || f.percent_of < 0. | None -> false) balances then [ Transaction_fee_below_zero ] else [])
             @ (if minimum_interest < 0 then [ Minimum_interest_below_zero ] else [])
             @ (match credit_cap with Some c when c < 0 -> [ Credit_cap_below_zero ] | _ -> [])
             @ (if minimum.floor < 0 then [ Minimum_floor_below_zero ] else [])
             @ (if List.exists (fun (b : balance_rule) -> b.min_percent < 0. || b.min_percent > 100.) balances
                 || List.exists (fun (d : deferred_plan) -> d.d_min_percent <= 0. || d.d_min_percent > 100.) deferred
                 || List.exists (fun (p : promo_plan) -> p.p_min_percent <= 0. || p.p_min_percent > 100.) promo
                 || List.exists (fun (x : transfer_plan) -> x.t_min_percent <= 0. || x.t_min_percent > 100.) transfer_offer then   (* a deferred plan always requires a payment: above 0 % (decided 7 Dec) *) [ Minimum_percent_outside_0_to_100 ] else [])
             @ (if clock_minutes cutoff < clock_minutes five_pm then [ Cutoff_before_5pm ] else [])
             @ (if late_fee_first < 0 || late_fee_repeat < 0 || annual_fee < 0 then [ Fee_below_zero ] else [])
             @ (if late_fee_first > safe_harbor_first || late_fee_repeat > safe_harbor_repeat then [ Late_fee_above_safe_harbor ] else [])
             @ (if 4 * annual_fee > limit then [ Annual_fee_above_quarter_of_limit ] else [])
             @ (match penalty_rate with Some p when p < lowest -> [ Penalty_rate_below_rate ] | _ -> [])   (* below every balance's rate: no penalty at all; above some: those keep their higher rate *)
             @ (if List.exists (fun (b : balance_rule) -> match b.offer with Some o -> o.months < 6 | None -> false) balances then [ Offer_shorter_than_6_months ] else [])
             @ (if List.exists (fun (d : deferred_plan) -> d.d_months < 6) deferred then [ Deferred_shorter_than_6_months ] else [])
             @ (if List.exists (fun (p : promo_plan) -> p.p_months < 6) promo || List.exists (fun (x : transfer_plan) -> match x.t_months with Some m -> m < 6 | None -> false) transfer_offer then [ Promo_shorter_than_6_months ] else [])
             @ (if List.exists (fun (x : transfer_plan) -> x.t_fee.flat < 0 || x.t_fee.percent_of < 0.) transfer_offer then [ Transaction_fee_below_zero ] else [])
             @ (if List.exists (fun (b : balance_rule) -> match b.offer with Some o -> o.offer_rate < 0. | None -> false) balances then [ Offer_rate_below_zero ] else [])
             @ (match review_return with Days_after_review n when n < 0 || n > 45 -> [ Review_return_outside_0_to_45_days ] | _ -> [])
             @ (match grace with
                | No_grace_period -> []
                | Grace_period n when n <> 1 && n <> 2 -> [ Grace_regain_not_1_or_2 ]
                | Grace_period _ ->
                  (* every statement 2024-2035: its due date's deadline is on or before the next statement day *)
                  let close_in y m = match statement_rule with
                    | Days_before_due n -> add_days (Option.get (Date.make y m (day_in y m due_day))) (-n)
                    | Fixed_day d -> Option.get (Date.make y m (day_in y m d)) in
                  let due_after c = match statement_rule with
                    | Days_before_due n -> add_days c n
                    | Fixed_day _ -> let rec go d = if d.Date.day = day_in d.Date.year d.Date.month due_day then d else go (Date.next d) in go (Date.next c) in
                  List.concat_map (fun y -> List.filter_map (fun m ->
                    let y', m' = if m = Dec then (y + 1, Jan) else (y, month_of_number (month_number m + 1)) in
                    let c = close_in y m and c' = close_in y' m' in
                    let due = due_after c in
                    if Date.compare (next_business_day due) c' > 0 then Some (Grace_deadline_after_next_statement due) else None) all_months)
                    (List.init 12 (fun i -> 2024 + i))) in
    if ps = [] then Ok { limit; rate; day_basis; compounding; due_day; statement_rule; minimum_interest; credit_cap; minimum; cutoff;
                         late_fee_first; late_fee_repeat; annual_fee; penalty_rate; review_return; grace; balances; minimum_to; judged_on; equal_rates; deferred; deferred_rank; promo; transfer_offer; plans_left_out_of_grace; floor_ordinary_only } else Error ps
end
type terms = Terms.t

(* ---------- statement ---------- *)
type statement_problem =
  | Period_ends_before_it_starts
  | Amount_below_zero                   (* purchases, payments, interest and fees are totals of positive amounts *)
  | Closing_does_not_add_up             (* closing = opening + purchases - payments + interest + fees *)
  | Due_under_21_days_after_close       (* 12 CFR 1026.5(b)(2)(ii) *)
  | Minimum_outside_0_to_closing        (* 0 <= minimum <= the closing balance owed *)
  | Past_due_above_minimum              (* the minimum includes the past due *)
  | Balances_do_not_add_up              (* the balances' purchases, interest and closings add up to the card's *)
  | Year_total_below_period             (* the year-to-date interest and fees include this statement's *)

(* A statement: what happened in one statement period, as the card shows it, with the minimum payment due.
   past_due  what was left unpaid of earlier minimums whose due date has passed; included in minimum.
   parts     each balance's purchases, interest and closing (12 CFR 1026.7(b)(4), (b)(6): interest and rates by balance);
             part_pay_by: for a deferred balance whose plan is running, the date it must be paid in full by to avoid its
             interest, on every statement during the plan (1026.7(b)(14)).
   part_rate: the balance's annual rate on the statement day, shown even when nothing was charged (1026.7(b)(4)).
   part_subject: for each annual rate applied to the balance in the period, the balance subject to it: the average over
             the period's days of the amounts it was applied to (1026.7(b)(5); comment 7(b)(5)-4.ii.C: one average daily
             balance per rate). A deferred balance's held days count only in the period its held interest is charged.
   interest_year, fees_year  total interest and total fees charged in the calendar year so far, this statement's included
             (statements are counted by the year of their closing date) (1026.7(b)(6)). *)
type statement_part = { part_purchases : money; part_interest : money; part_closing : money; part_pay_by : date option; part_subject : (float * money) list; part_rate : float }
module Statement : sig
  type t = private { from_ : date; closed_on : date; opening : money; purchases : money; payments : money;
                     interest : money; late_fees : money; annual_fees : money; transaction_fees : money; closing : money; due : date; past_due : money; minimum : money;
             interest_year : money; fees_year : money; parts : statement_part list }
  val make : from_:date -> closed_on:date -> opening:money -> purchases:money -> payments:money -> interest:money ->
    late_fees:money -> annual_fees:money -> transaction_fees:money -> closing:money -> due:date -> past_due:money -> minimum:money -> interest_year:money -> fees_year:money -> parts:statement_part list -> (t, statement_problem list) result
end = struct
  type t = { from_ : date; closed_on : date; opening : money; purchases : money; payments : money;
             interest : money; late_fees : money; annual_fees : money; transaction_fees : money; closing : money; due : date; past_due : money; minimum : money;
             interest_year : money; fees_year : money; parts : statement_part list }
  let make ~from_ ~closed_on ~opening ~purchases ~payments ~interest ~late_fees ~annual_fees ~transaction_fees ~closing ~due ~past_due ~minimum ~interest_year ~fees_year ~parts =
    let ps = (if Date.compare closed_on from_ < 0 then [ Period_ends_before_it_starts ] else [])
             @ (if purchases < 0 || payments < 0 || interest < 0 || late_fees < 0 || annual_fees < 0 || transaction_fees < 0 then [ Amount_below_zero ] else [])
             @ (if closing <> opening + purchases - payments + interest + late_fees + annual_fees + transaction_fees then [ Closing_does_not_add_up ] else [])
             @ (if Date.compare due closed_on <= 0 || days_between closed_on due < 21 then [ Due_under_21_days_after_close ] else [])
             @ (if minimum < 0 || minimum > max 0 closing then [ Minimum_outside_0_to_closing ] else [])
             @ (if past_due < 0 || past_due > minimum then [ Past_due_above_minimum ] else [])
             @ (let sum f = List.fold_left (fun a p -> a + f p) 0 parts in
                if sum (fun p -> p.part_purchases) <> purchases || sum (fun p -> p.part_interest) <> interest
                   || sum (fun p -> p.part_closing) <> max 0 closing || List.exists (fun p -> p.part_closing < 0) parts then [ Balances_do_not_add_up ] else [])
             @ (if interest_year < interest || fees_year < late_fees + annual_fees + transaction_fees then [ Year_total_below_period ] else []) in
    if ps = [] then Ok { from_; closed_on; opening; purchases; payments; interest; late_fees; annual_fees; transaction_fees; closing; due; past_due; minimum; interest_year; fees_year; parts } else Error ps
end
type statement = Statement.t

(* ---------- an amount due ----------
   What a statement's minimum leaves to be paid, by its due date. Payments made after the statement closes count toward
   it, oldest amount due first; what is left after the deadline is past due.
   deadline  the due date, or the next business day when the due date isn't one (12 CFR 1026.10(d): a payment received
             on the next business day is not late). The due date itself never moves.
   statement_minimum  the whole minimum of the statement (past due included): the cap on a late fee for missing it
             (12 CFR 1026.52(b)(2)(i)(A): no more than "the required minimum periodic payment due immediately prior"). *)
type due_problem = Due_amount_not_above_zero | Due_not_after_statement | Deadline_not_next_business_day | Due_above_statement_minimum
module Due : sig
  type t = private { statement_closed : date; due_on : date; deadline : date; left : money; statement_minimum : money }
  val make : statement_closed:date -> due_on:date -> deadline:date -> left:money -> statement_minimum:money -> (t, due_problem list) result
end = struct
  type t = { statement_closed : date; due_on : date; deadline : date; left : money; statement_minimum : money }
  let make ~statement_closed ~due_on ~deadline ~left ~statement_minimum =
    let ps = (if left <= 0 then [ Due_amount_not_above_zero ] else [])
             @ (if Date.compare due_on statement_closed <= 0 then [ Due_not_after_statement ] else [])
             @ (if Date.compare deadline (next_business_day due_on) <> 0 then [ Deadline_not_next_business_day ] else [])
             @ (if left > statement_minimum then [ Due_above_statement_minimum ] else []) in
    if ps = [] then Ok { statement_closed; due_on; deadline; left; statement_minimum } else Error ps
end
type due = Due.t

(* ---------- grace window ----------
   From a statement's close to its deadline nobody knows yet whether it will be paid in full, so interest that depends on
   it is worked out every day and held. On the deadline it is settled: paid in full, the held interest is dropped; not,
   it is kept, recalculated on only the part of the statement left unpaid (12 CFR 1026.54(a)(1)(ii)), and charged on the
   next statement.
   statement   the statement's New Balance (what it closed at)     deadline  its due date, or the next business day
   paid        payments since it closed                             holds_statement  the statement was in grace, so
   per_dollar  interest one dollar of it would have built up        interest on it is held (per_dollar), not charged
               since the close (compounded or not, at the day's rate)
   holds_new   interest on what is added after the close (purchases, fees) is held: paying this statement in full
               would make them interest-free (it is, unless 2 statements in a row are needed and this is the first)
   held_new    that held interest, in cents, unrounded *)
type window = { statement : money; deadline : date; paid : money; holds_statement : bool; holds_new : bool }

(* One balance's numbers (level 3). The card's balance, unpaid fees, unpaid interest and built-up interest are their
   totals (a credit is held on the card: every balance is then 0).
   amount        what is owed in this balance, charged interest and fees included
   unpaid_fees, unpaid_interest   the parts of it that are fees and interest (payments clear fees, then interest, then
                 borrowed money, inside each balance)
   accrued       interest built up since the last statement, unrounded, at this balance's rate
   purchases     borrowed into it since the last statement
   on_stmt       what is left of its amount on the last statement (payments reduce it first; for judging payments on the statement)
   With a grace period, between a statement's close and its deadline (the card's window):
   stmt, paid    what this balance closed at, and the payments that reached it since
   per_dollar    interest one dollar of it would have built up since the close (held while it was in grace)
   held_new      held interest on what was added to it since the close *)
(* card_fees: late fees charged into it this period (left out of its base for the minimum, then added in full) *)
(* subject: this period's daily amounts a rate was applied to, summed, by annual rate (1026.7(b)(5): the balance subject to
   interest rate is their average over the period). Days on which grace means no interest is charged add nothing (decided 9 Dec).
   grace_held, stmt_days: in the window, the amounts held interest built on, and the days the statement's interest was
   held, by rate: they join subject if the grace period is lost on the deadline. *)
(* A deferred purchase's balance (level 4):
   bought_on, ends_on   the purchase day and the day it must be paid in full by (inclusive)
   last_two_from        from the day after this statement date, the excess goes to it first: the last two statement periods
                        whose due date is on or before ends_on (12 CFR 1026.53(b)(1)(i); comment 53(b)-2)
   built                interest built up and held, unrounded, in cents
   holding              interest is held (false while the 60-day penalty has charged it; true again after it ends)
   ended                its end date has passed: an ordinary balance from then
   built_at_close       what was held at the last statement (the part of a later charge that built up in earlier periods)
   subject_held         this period's daily amounts its held interest built on, by rate: they join the balance subject to
                        interest rate if this period charges the held interest (comment 7(b)-1.ii) *)
(* deferred: a deferred-interest purchase (D); otherwise a promotional-rate purchase (P), which never holds interest *)
(* transfer: a promotional-rate lot made under the transfer offer (T), not a promotional purchase (P) *)
type lot = { deferred : bool; transfer : bool; plan : int; bought_on : date; ends_on : date; last_two_from : date; built : float; holding : bool; ended : bool; built_at_close : float;
             subject_held : (float * float) list }
type part = { amount : money; unpaid_fees : money; unpaid_interest : money; accrued : float; purchases : money; on_stmt : money;
              stmt : money; paid : money; per_dollar : float; held_new : float; card_fees : money; lot : lot option;
              old_held : float; subject : (float * float) list; grace_held : (float * float) list; stmt_days : (float * int) list }   (* of its interest to be charged, the part that is held interest from earlier periods *)
let empty_part = { amount = 0; unpaid_fees = 0; unpaid_interest = 0; accrued = 0.; purchases = 0; on_stmt = 0; stmt = 0; paid = 0; per_dollar = 0.; held_new = 0.; card_fees = 0; lot = None; old_held = 0.; subject = []; grace_held = []; stmt_days = [] }

(* ---------- state ---------- *)
type state_problem =
  | Unpaid_interest_outside_balance     (* 0 <= unpaid fees + unpaid interest <= the balance owed (0 when in credit) *)
  | Built_up_interest_below_zero
  | Period_totals_below_zero
  | Next_statement_not_ahead            (* period_from <= next_close and today <= next_close *)
  | Credit_over_cap
  | Amounts_due_above_balance           (* what is due can't be more than what is owed *)
  | Amounts_due_out_of_order            (* oldest first *)
  | Pending_payment_not_above_zero
  | Penalty_stage_invalid               (* a penalty stage on a card without a penalty rate, or an on-time count outside 0-5 *)
  | Charged_off_after_today
  | Grace_values_invalid                (* in a row outside 0-2, held amounts below zero, payments below zero *)
  | Balances_do_not_match_the_card      (* one per balance in the terms; each 0 or more, fees + interest within it; they
                                           add up to the card's balance (0 in credit), unpaid fees, unpaid interest, built-up interest *)

(* What is true at the start of a day.
   opened_on        the day the card was opened (annual fee: that day and each anniversary)
   today            the date
   balance          what is owed, charged interest included. Above the limit is possible (interest can put it there).
                    Below zero is a credit (12 CFR 1026.11); a credit earns no interest.
   unpaid_fees      the part of the balance that is fees not yet paid off; payments clear these first.
   unpaid_interest  the part of the balance that is charged interest not yet paid off; cleared after fees.
                    (Both only change amounts without compounding; with it they show how much borrowed money is paid off.)
   accrued          interest built up since the last statement, not yet charged, in cents, unrounded.
   period_*         what happened since the last statement, for the next statement.
   cycles           statements closed so far.
   last_late_cycle  the statement period (cycles at the time) in which the last late fee was charged, if any.
   stage            the rate stage: normal, notice given (with the day the penalty rate starts), or penalty (with the
                    on-time count toward the six that bring the rate back).
   next_close       the day the current statement period ends.
   statements       all statements so far, newest first.
   dues             minimum amounts still to be paid, oldest first (each with its due date and deadline).
   pending          payments made after the cut-off today: they count tomorrow (posted at the start of the next day).
   charged_off      the day the card was charged off, if it was: the end (Rules.charged_off_today). Nothing happens after it.
   paid_in_a_row    statements paid in full by their deadline in a row (0-2), for getting the grace period back.
   in_grace         purchases in this period are interest-free (decided on the last deadline).
   window           the last statement, between its close and its deadline (grace period cards only).
   parts            each balance's numbers, in the terms' order (balance, unpaid fees and interest, accrued: their totals).
   interest_so_far  all interest charged since the start. *)
module State : sig
  type t = private { opened_on : date; today : date; balance : money; unpaid_fees : money; unpaid_interest : money; accrued : float;
                     period_from : date; period_opening : money; period_purchases : money; period_payments : money; period_late_fees : money; period_annual_fees : money; period_transaction_fees : money;
                     next_close : date; statements : statement list; interest_so_far : money; dues : due list; pending : money list; cycles : int; last_late_cycle : int option; stage : rate_stage; charged_off : date option;
                     paid_in_a_row : int; in_grace : bool; window : window option; parts : part list }
  val make : terms -> opened_on:date -> today:date -> balance:money -> unpaid_fees:money -> unpaid_interest:money -> accrued:float -> period_from:date ->
    period_opening:money -> period_purchases:money -> period_payments:money -> period_late_fees:money -> period_annual_fees:money -> period_transaction_fees:money ->
    next_close:date -> statements:statement list -> interest_so_far:money -> dues:due list -> pending:money list -> cycles:int ->
    last_late_cycle:int option -> stage:rate_stage -> charged_off:date option ->
    paid_in_a_row:int -> in_grace:bool -> window:window option -> parts:part list -> (t, state_problem list) result
  (* The same state with some values changed, checked again. *)
  val update : terms -> t -> ?today:date -> ?balance:money -> ?unpaid_fees:money -> ?unpaid_interest:money -> ?accrued:float -> ?period_from:date ->
    ?period_opening:money -> ?period_purchases:money -> ?period_payments:money -> ?period_late_fees:money -> ?period_annual_fees:money -> ?period_transaction_fees:money ->
    ?next_close:date -> ?statements:statement list -> ?interest_so_far:money -> ?dues:due list -> ?pending:money list -> ?cycles:int ->
    ?last_late_cycle:int option -> ?stage:rate_stage -> ?charged_off:date option ->
    ?paid_in_a_row:int -> ?in_grace:bool -> ?window:window option -> ?parts:part list -> unit -> (t, state_problem list) result
end = struct
  type t = { opened_on : date; today : date; balance : money; unpaid_fees : money; unpaid_interest : money; accrued : float;
             period_from : date; period_opening : money; period_purchases : money; period_payments : money; period_late_fees : money; period_annual_fees : money; period_transaction_fees : money;
             next_close : date; statements : statement list; interest_so_far : money; dues : due list; pending : money list; cycles : int; last_late_cycle : int option; stage : rate_stage; charged_off : date option;
             paid_in_a_row : int; in_grace : bool; window : window option; parts : part list }
  let check (t : terms) f =
    let ps = (if f.unpaid_interest < 0 || f.unpaid_fees < 0 || f.unpaid_fees + f.unpaid_interest > max 0 f.balance then [ Unpaid_interest_outside_balance ] else [])
             @ (if f.accrued < 0. then [ Built_up_interest_below_zero ] else [])
             @ (if f.period_purchases < 0 || f.period_payments < 0 || f.period_late_fees < 0 || f.period_annual_fees < 0 || f.period_transaction_fees < 0 || f.interest_so_far < 0 || f.cycles < 0 then [ Period_totals_below_zero ] else [])
             @ (if Date.compare f.period_from f.next_close > 0 || Date.compare f.today f.next_close > 0 then [ Next_statement_not_ahead ] else [])
             @ (match t.Terms.credit_cap with Some c when f.balance < -c -> [ Credit_over_cap ] | _ -> [])
             @ (if List.fold_left (fun a (d : due) -> a + d.left) 0 f.dues > max 0 f.balance then [ Amounts_due_above_balance ] else [])
             @ (let rec ok = function (a : due) :: ((b : due) :: _ as tl) -> Date.compare a.due_on b.due_on <= 0 && ok tl | _ -> true in
                if ok f.dues then [] else [ Amounts_due_out_of_order ])
             @ (if List.exists (fun a -> a <= 0) f.pending then [ Pending_payment_not_above_zero ] else [])
             @ (match f.stage, t.Terms.penalty_rate with
                | (Notice_given _ | Penalty _), None -> [ Penalty_stage_invalid ]
                | Penalty p, _ when p.on_time < 0 || p.on_time > 5 -> [ Penalty_stage_invalid ]
                | _ -> [])
             @ (match f.charged_off with Some d when Date.compare d f.today > 0 -> [ Charged_off_after_today ] | _ -> [])
             @ (if f.paid_in_a_row < 0 || f.paid_in_a_row > 2 || (match f.window with Some w -> w.paid < 0 | None -> false)
                   || List.exists (fun (p : part) -> p.paid < 0 || p.per_dollar < 0. || p.held_new < 0.) f.parts then [ Grace_values_invalid ] else [])
             @ (let sum g = List.fold_left (fun a (p : part) -> a + g p) 0 f.parts in
                let n = List.length t.Terms.balances in
                if List.length f.parts < n
                   || List.exists (fun (j, (p : part)) -> (p.lot <> None) <> (j >= n) || (match p.lot with Some l -> l.built < 0. | None -> false))
                        (List.mapi (fun j p -> (j, p)) f.parts)
                   || (t.Terms.deferred = [] && t.Terms.promo = [] && t.Terms.transfer_offer = [] && List.length f.parts > n)
                   || List.exists (fun (p : part) -> match p.lot with
                        | Some l -> l.plan < 0 || l.plan >= List.length (if l.deferred then List.map ignore t.Terms.deferred else if l.transfer then List.map ignore t.Terms.transfer_offer else List.map ignore t.Terms.promo)
                        | None -> false) f.parts
                   || List.exists (fun (p : part) -> p.amount < 0 || p.unpaid_fees < 0 || p.unpaid_interest < 0 || p.unpaid_fees + p.unpaid_interest > p.amount || p.accrued < 0. || p.purchases < 0) f.parts
                   || sum (fun (p : part) -> p.amount) <> max 0 f.balance || sum (fun (p : part) -> p.unpaid_fees) <> f.unpaid_fees
                   || sum (fun (p : part) -> p.unpaid_interest) <> f.unpaid_interest
                   || Float.abs (List.fold_left (fun a (p : part) -> a +. p.accrued) 0. f.parts -. f.accrued) > 1e-6
                then [ Balances_do_not_match_the_card ] else []) in
    if ps = [] then Ok f else Error ps
  let make t ~opened_on ~today ~balance ~unpaid_fees ~unpaid_interest ~accrued ~period_from ~period_opening ~period_purchases ~period_payments
      ~period_late_fees ~period_annual_fees ~period_transaction_fees ~next_close ~statements ~interest_so_far ~dues ~pending ~cycles ~last_late_cycle ~stage ~charged_off ~paid_in_a_row ~in_grace ~window ~parts =
    check t { opened_on; today; balance; unpaid_fees; unpaid_interest; accrued; period_from; period_opening; period_purchases; period_payments;
              period_late_fees; period_annual_fees; period_transaction_fees; next_close; statements; interest_so_far; dues; pending; cycles; last_late_cycle; stage; charged_off; paid_in_a_row; in_grace; window; parts }
  let update t s ?(today = s.today) ?(balance = s.balance) ?(unpaid_fees = s.unpaid_fees) ?(unpaid_interest = s.unpaid_interest)
      ?(accrued = s.accrued) ?(period_from = s.period_from) ?(period_opening = s.period_opening) ?(period_purchases = s.period_purchases)
      ?(period_payments = s.period_payments) ?(period_late_fees = s.period_late_fees) ?(period_annual_fees = s.period_annual_fees) ?(period_transaction_fees = s.period_transaction_fees)
      ?(next_close = s.next_close) ?(statements = s.statements) ?(interest_so_far = s.interest_so_far) ?(dues = s.dues)
      ?(pending = s.pending) ?(cycles = s.cycles) ?(last_late_cycle = s.last_late_cycle) ?(stage = s.stage) ?(charged_off = s.charged_off)
      ?(paid_in_a_row = s.paid_in_a_row) ?(in_grace = s.in_grace) ?(window = s.window) ?(parts = s.parts) () =
    check t { opened_on = s.opened_on; today; balance; unpaid_fees; unpaid_interest; accrued; period_from; period_opening; period_purchases; period_payments;
              period_late_fees; period_annual_fees; period_transaction_fees; next_close; statements; interest_so_far; dues; pending; cycles; last_late_cycle; stage; charged_off; paid_in_a_row; in_grace; window; parts }
end
type state = State.t

(* ---------- actions and rows ---------- *)
type plan_kind = Deferred_purchase | Promo_purchase | Plan_transfer
(* Borrow: into the first balance (a one-balance card's only one). Borrow_in: a use of the card that goes into balance i
   (0 = the first), as the terms route it. *)
type action = Borrow of money | Borrow_in of int * money | Pay of money * clock     (* a payment at a time of day *)
            | Borrow_deferred of money                                                (* a purchase under the deferred plan *)
            | Borrow_promo of money                                                   (* a purchase under the promotional plan *)
            | Transfer_offer of money                                                 (* a balance transfer under the transfer offer *)
            | Under_plan of plan_kind * int * money                                   (* the same, under the n-th plan of its kind (0 = the first) *)

type what = Borrowed | Paid | Interest | Late_fee | Annual_fee | Transaction_fee
type row_problem = Row_amount_not_above_zero
module Row : sig
  type t = private { on_ : date; what : what; amount : money; balance_after : money; part : int option }
  val make : ?part:int -> on_:date -> what:what -> amount:money -> balance_after:money -> unit -> (t, row_problem list) result
end = struct
  type t = { on_ : date; what : what; amount : money; balance_after : money; part : int option }
  let make ?part ~on_ ~what ~amount ~balance_after () = if amount <= 0 then Error [ Row_amount_not_above_zero ] else Ok { on_; what; amount; balance_after; part }
end
type row = Row.t

(* The rules only ever build values that should be valid; a refusal there is a bug in the engine, so it stops the run. *)
exception Engine_bug of string
let must what = function Ok x -> x | Error _ -> raise (Engine_bug what)
