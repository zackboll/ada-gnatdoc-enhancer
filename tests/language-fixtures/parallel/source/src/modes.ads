--  SPDX-License-Identifier: Apache-2.0
--  A literal as a default value.
package Modes is

   --  Execution modes.
   type Mode is (Sequential, Parallel, Mixed);

   --  Select a mode.
   --  @param Item The mode.
   procedure Choose (Item : Mode := Parallel);

end Modes;
