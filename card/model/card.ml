(* ============================================================================================================
   CARD (layer 1): what exists, and the makers that check it.
   Level 0: a limit, one yearly rate, interest every day, borrow up to what's available, pay any amount (extra is a credit).
   Level 1, step 1: the card has dates. A statement closes once a month, the interest built up since the last one is
   charged on it as one row, and each statement has a due date. Nothing happens yet if the due date passes: the minimum,
   late fee, penalty rate and charge-off are the next steps (README.md).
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
   Days_before_due n   n days before each due date; the due date is fixed, the statement date moves with month
                       lengths (by at most 3 days). Reported for American Express (25 days).
   Fixed_day d         the same day every month (Chase: "the same day of each month, even if it falls on a weekend");
                       the gap to the due date then changes with month lengths, so the maker checks every month.
   A third rule, a fixed day moved off weekends and holidays (U.S. Bank), needs a holiday calendar: timing layer. *)
type statement_rule = Days_before_due of int | Fixed_day of day_of_month

type problem =
  | Limit_not_above_zero                (* a card with nothing to borrow isn't a credit card *)
  | Rate_below_zero                     (* no upper limit: there is no general federal cap (CRS IF12861, Mar 2026) *)
  | Gap_under_21_days of int            (* 12 CFR 1026.5(b)(2)(ii): the statement at least 21 days before the due date *)
  | Due_under_21_days_after_statement of { in_month : month; days : int }

(* Days from the statement closing in month m (year y) to the next due day: fixed-day cards only. *)
let fixed_gap y m ~statement_day ~due_day =
  let s = day_in y m statement_day and d_same = day_in y m due_day in
  if d_same > s then d_same - s
  else let y', m' = if m = Dec then (y + 1, Jan) else (y, month_of_number (month_number m + 1)) in
    days_in y m - s + day_in y' m' due_day

(* The card's terms: fixed when the card is opened. The due day is the same date every month (12 CFR 1026.7(b)(11);
   comment 7(b)(11)-6: a numbered day, or the last day of the month), so it is a day_of_month: 1..28 or Last_day. *)
module Terms : sig
  type t = private { limit : money; rate : percent; day_basis : day_basis; compounding : compounding;
                     due_day : day_of_month; statement_rule : statement_rule }
  val make : ?day_basis:day_basis -> ?compounding:compounding -> ?statement_rule:statement_rule ->
    limit:money -> rate:percent -> due_day:day_of_month -> unit -> (t, problem list) result
end = struct
  type t = { limit : money; rate : percent; day_basis : day_basis; compounding : compounding;
             due_day : day_of_month; statement_rule : statement_rule }
  let make ?(day_basis = Days_360) ?(compounding = Compounded_daily) ?(statement_rule = Days_before_due 25)
      ~limit ~rate ~due_day () =
    let dates = match statement_rule with
      | Days_before_due n -> if n < 21 then [ Gap_under_21_days n ] else []
      | Fixed_day statement_day ->            (* every month of a leap year and a common year *)
        List.sort_uniq compare (List.concat_map (fun y -> List.filter_map (fun m ->
          let g = fixed_gap y m ~statement_day ~due_day in
          if g < 21 then Some (Due_under_21_days_after_statement { in_month = m; days = g }) else None) all_months) [ 2024; 2025 ]) in
    let ps = (if limit <= 0 then [ Limit_not_above_zero ] else []) @ (if rate < 0. then [ Rate_below_zero ] else []) @ dates in
    if ps = [] then Ok { limit; rate; day_basis; compounding; due_day; statement_rule } else Error ps
end
type terms = Terms.t

(* A statement: what happened in one statement period, as the card shows it. Closing = opening + purchases - payments
   + interest. No minimum yet. *)
type statement = { from_ : date; closed_on : date; opening : money; purchases : money; payments : money;
                   interest : money; closing : money; due : date }

(* What is true at the start of a day.
   today            the date
   balance          what is owed, charged interest included. Above the limit is possible (interest can put it there).
                    Below zero is a credit (12 CFR 1026.11); a credit earns no interest.
   unpaid_interest  the part of the balance that is charged interest not yet paid off (only matters without compounding).
   accrued          interest built up since the last statement, not yet charged, in cents, unrounded. Charged (rounded to
                    the cent) as one row when the statement closes.
   period_*         what happened since the last statement, for the next statement.
   next_close       the day the current statement period ends.
   statements       all statements so far, newest first.
   interest_so_far  all interest charged since the start. *)
type state = { today : date; balance : money; unpaid_interest : money; accrued : float;
               period_from : date; period_opening : money; period_purchases : money; period_payments : money;
               next_close : date; statements : statement list; interest_so_far : money }

(* What a person can do. *)
type action = Borrow of money | Pay of money

(* What gets recorded: one row per movement, like a bank shows. *)
type what = Borrowed | Paid | Interest
type row = { on_ : date; what : what; amount : money; balance_after : money }
