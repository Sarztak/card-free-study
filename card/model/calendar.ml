(* ============================================================================================================
   CALENDAR (layer 1): months, dates, monthly day rules. Copied from the Money Life world model
   (credit-card-payment-rules/world/calendar.ml, lines 7-67) without its holidays; added: add_days, days_between,
   of_string. Holidays and business days are left for the timing layer.
   ============================================================================================================ *)

type month = Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec
type weekday = Mon | Tue | Wed | Thu | Fri | Sat | Sun

(* Leap year: divisible by 4, except centuries, unless divisible by 400 (2024 yes, 2100 no, 2000 yes). *)
let is_leap (y : int) = (y mod 4 = 0 && y mod 100 <> 0) || y mod 400 = 0

let days_in (y : int) (m : month) =
  match m with
  | Feb -> if is_leap y then 29 else 28
  | Apr | Jun | Sep | Nov -> 30
  | Jan | Mar | May | Jul | Aug | Oct | Dec -> 31

module Date : sig
  type t = private { year : int; month : month; day : int }
  val make : int -> month -> int -> t option      (* None when the day isn't in that month of that year *)
  val next : t -> t                                (* the following day *)
  val prev : t -> t
  val compare : t -> t -> int
  val to_string : t -> string                      (* 2026-12-01 *)
end = struct
  type t = { year : int; month : month; day : int }
  let make year month day = if day >= 1 && day <= days_in year month then Some { year; month; day } else None
  let months = [| Jan; Feb; Mar; Apr; May; Jun; Jul; Aug; Sep; Oct; Nov; Dec |]
  let index m = let rec go i = if months.(i) = m then i else go (i + 1) in go 0
  let next d =
    if d.day < days_in d.year d.month then { d with day = d.day + 1 }
    else if d.month = Dec then { year = d.year + 1; month = Jan; day = 1 }
    else { d with month = months.(index d.month + 1); day = 1 }
  let prev d =
    if d.day > 1 then { d with day = d.day - 1 }
    else if d.month = Jan then { year = d.year - 1; month = Dec; day = 31 }
    else let m = months.(index d.month - 1) in { d with month = m; day = days_in d.year m }
  let compare a b = Stdlib.compare (a.year, index a.month, a.day) (b.year, index b.month, b.day)
  let to_string d = Printf.sprintf "%04d-%02d-%02d" d.year (index d.month + 1) d.day
end
type date = Date.t
(* Valid: year any; month one of 12; day 1 .. days_in year month (28, 29, 30 or 31). The weekday and whether it is a business day follow from the date (never stored). *)

(* A rule that repeats every month (a payday, a due day), not a date. A rule must hold in every month without an exception (user): Day n only where every month has that day, 1..28; anything at the end of the month is said as Last_day ("the 15th and the last day": Feb 28 or 29, Apr 30, May 31). "The 30th" is not a rule. *)
module Day_of_month : sig
  type t = private Day of int | Last_day
  val day : int -> t option                        (* None outside 1..28 *)
  val last_day : t
end = struct
  type t = Day of int | Last_day
  let day n = if n >= 1 && n <= 28 then Some (Day n) else None
  let last_day = Last_day
end
type day_of_month = Day_of_month.t

(* Facts that follow from a date or a month (2026-12-02): the twelve months in order, a date's weekday, and the actual day a monthly rule falls on in a given month. *)
let all_months = [ Jan; Feb; Mar; Apr; May; Jun; Jul; Aug; Sep; Oct; Nov; Dec ]
let month_number m = let rec go i = function [] -> 0 | x :: r -> if x = m then i else go (i + 1) r in go 1 all_months
let weekday_of (d : date) =                          (* Sakamoto's method; 0 = Sunday *)
  let t = [| 0; 3; 2; 5; 0; 3; 5; 1; 4; 6; 2; 4 |] in
  let m = month_number d.Date.month in
  let y = if m < 3 then d.Date.year - 1 else d.Date.year in
  match (y + y / 4 - y / 100 + y / 400 + t.(m - 1) + d.Date.day) mod 7 with
  | 0 -> Sun | 1 -> Mon | 2 -> Tue | 3 -> Wed | 4 -> Thu | 5 -> Fri | _ -> Sat
let day_in (y : int) (m : month) (r : day_of_month) =
  match r with Day_of_month.Day n -> n | Day_of_month.Last_day -> days_in y m

(* Added for the card. *)
let rec add_days (d : date) n = if n = 0 then d else if n > 0 then add_days (Date.next d) (n - 1) else add_days (Date.prev d) (n + 1)
let days_between (a : date) (b : date) =            (* b - a in days; a <= b *)
  let rec go d n = if Date.compare d b >= 0 then n else go (Date.next d) (n + 1) in go a 0
let month_of_number n = List.nth all_months (n - 1)
let date y m d = match Date.make y (month_of_number m) d with Some x -> x | None -> invalid_arg "date"
