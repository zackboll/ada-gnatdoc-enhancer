--  X3: a body declaration hides the use-visible name (conservative rejection).
with Lib.Shared;
package Lib.Hide is
   function Same (Value : Integer) return Lib.Shared.Outcome;
end Lib.Hide;
