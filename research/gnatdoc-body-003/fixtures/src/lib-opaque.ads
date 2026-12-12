--  X2: USE of a package outside the parsed inventory cannot be enumerated.
with Lib.Shared;
package Lib.Opaque is
   function Next (Value : Integer) return Lib.Shared.Outcome;
end Lib.Opaque;
