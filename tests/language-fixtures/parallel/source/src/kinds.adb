--  SPDX-License-Identifier: Apache-2.0
package body Kinds is

   function Next (Item : Parallel) return Parallel is
   begin
      if Item = Parallel'Last then
         return Zero;
      end if;
      return Item + 1;
   end Next;

end Kinds;
