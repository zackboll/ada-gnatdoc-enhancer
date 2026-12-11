--  X8: identical spelling, different declarations. In the body, Shared and
--  Other are local package renamings that swap the sibling units.
with Lib.Shared;
with Lib.Other;
package Lib.Swap is
   function Pick (Value : Integer) return Shared.Outcome;
   function Pick (Value : Integer) return Other.Outcome;
end Lib.Swap;
