with Interfaces;
package body Lib.Opaque is
   use Lib.Shared;
   use Interfaces;

   function Next (Value : Integer) return Outcome is (if Value = 0 then Ok else Failed);
end Lib.Opaque;
