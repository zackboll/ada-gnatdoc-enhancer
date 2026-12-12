--  BODY-003 negative and overload controls (valid Ada).
with Lib.Shared;
with Lib.Other;
package Lib.Neg is
   --  X1: overloads whose result marks share the simple name Outcome. Suffix
   --  matching cannot separate them; the body spells one of them as a bare
   --  use-visible Outcome (E9 overload control).
   function Pick (Value : Integer) return Lib.Shared.Outcome;
   function Pick (Value : Integer) return Lib.Other.Outcome;
   --  X4: inside the body a WITHed child makes Shared denote Lib.Neg.Shared.
   function Probe return Shared.Outcome;
   --  X5: selected-name default (outside the single-identifier rule).
   procedure Report_Mode (Value : Lib.Shared.Outcome := Lib.Shared.Ok);
   --  X6: same value, different literal spelling (conformant, not proven).
   procedure Scale (Ratio : Float := 1.0);
   --  X7: anonymous access-to-object formal (outside E6).
   procedure Hold (Ref : access Integer);
end Lib.Neg;
