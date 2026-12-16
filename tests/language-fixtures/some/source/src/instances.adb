--  SPDX-License-Identifier: Apache-2.0
package body Instances is

   function Keep (Value : Integer) return Integer is
   begin
      return Some.Keep (Value);
   end Keep;

   function Open (Item : Kept.Some) return Integer is
   begin
      return Item.Value;
   end Open;

end Instances;
