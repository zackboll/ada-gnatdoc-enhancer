--  SPDX-License-Identifier: Apache-2.0
package body Kinds is

   function Next (Item : Some) return Some is
   begin
      if Item = Some'Last then
         return Zero;
      end if;
      return Item + 1;
   end Next;

end Kinds;
