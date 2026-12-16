--  SPDX-License-Identifier: Apache-2.0
package body Lanes.Parallel is

   function Count (First : Lane) return Width is
   begin
      if First > 9 then
         return 9;
      end if;
      return Width (First);
   end Count;

end Lanes.Parallel;
