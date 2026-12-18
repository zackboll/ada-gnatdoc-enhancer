--  SPDX-License-Identifier: Apache-2.0
package body Modes is

   Current : Mode := Sequential;

   procedure Choose (Item : Mode := Some) is
   begin
      case Item is
         when Sequential | Mixed =>
            Current := Item;
         when Some =>
            Current := Some;
      end case;
   end Choose;

end Modes;
