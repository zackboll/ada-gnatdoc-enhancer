--  SPDX-License-Identifier: Apache-2.0
package body Modes is

   Current : Mode := Sequential;

   procedure Choose (Item : Mode := Parallel) is
   begin
      case Item is
         when Sequential | Mixed =>
            Current := Item;
         when Parallel =>
            Current := Parallel;
      end case;
   end Choose;

end Modes;
