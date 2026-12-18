--  SPDX-License-Identifier: Apache-2.0
with Ada.Text_IO;
package body Renamings is

   procedure Touch (Item : in out Natural) is
   begin
      Item := Item + 1;
   end Touch;

   procedure Bump (Item : in out Natural) renames Touch;

   procedure Say (Item : String) renames Ada.Text_IO.Put_Line;

end Renamings;
