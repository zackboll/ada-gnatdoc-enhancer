--  SPDX-License-Identifier: Apache-2.0
--  A literal as a default value.
package Modes is

   --  Execution modes.
   type Mode is (Sequential, Some, Mixed);

   --  Select a mode.
   --  @param Item The mode.
   procedure Choose (Item : Mode := Some);

end Modes;
