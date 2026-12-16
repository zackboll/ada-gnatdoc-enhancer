--  SPDX-License-Identifier: Apache-2.0
package body Lanes.Users is

   use type Lanes.Some.Width;

   function Widen (Value : Lanes.Some.Width) return Lanes.Some.Width is
      package Some renames Lanes.Some;
   begin
      return Value + Some.Count (First => 1);
   end Widen;

end Lanes.Users;
