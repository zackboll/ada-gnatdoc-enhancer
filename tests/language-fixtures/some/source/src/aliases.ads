--  SPDX-License-Identifier: Apache-2.0
--  Renamings from and to the word.
package Aliases is

   --  Renamed operation.
   --  @param Value A value.
   --  @return The next one.
   function Some (Value : Integer) return Integer;

   --  Another name for it.
   --  @param Value A value.
   --  @return The next one.
   function Alias (Value : Integer) return Integer renames Some;

end Aliases;
