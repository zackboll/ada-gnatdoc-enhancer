--  SPDX-License-Identifier: Apache-2.0
package body Instances is

   function Keep (Value : Integer) return Integer is
   begin
      return Parallel.Keep (Value);
   end Keep;

   function Open (Item : Kept.Parallel) return Integer is
   begin
      return Item.Value;
   end Open;

end Instances;
