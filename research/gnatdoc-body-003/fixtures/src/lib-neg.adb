with Lib.Neg.Shared;
package body Lib.Neg is
   use Lib.Other;

   function Pick (Value : Integer) return Outcome is (if Value = 0 then Yes else No);

   function Pick (Value : Integer) return Lib.Shared.Outcome is
     (if Value = 0 then Lib.Shared.Ok else Lib.Shared.Failed);

   --  Body-only overload: here Shared denotes Lib.Neg.Shared (RM 8.3).
   function Probe return Shared.Outcome is (Shared.Maybe);

   function Probe return Lib.Shared.Outcome is (Lib.Shared.Ok);

   procedure Report_Mode (Value : Lib.Shared.Outcome := Lib.Shared.Ok) is
   begin
      null;
   end Report_Mode;

   procedure Scale (Ratio : Float := 1.00) is
   begin
      null;
   end Scale;
   procedure Hold (Ref : access Integer) is
   begin
      null;
   end Hold;
end Lib.Neg;
