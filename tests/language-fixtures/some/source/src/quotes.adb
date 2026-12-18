--  SPDX-License-Identifier: Apache-2.0
package body Quotes is

   --  The bodies are not in the order of the specification.
   function Is_Delimiter (Item : Some) return Boolean is
   begin
      case Item is
         when Some'('(') | Some'(')') | SOME'(';') => return True;
         when some'('"') | Some'(''') => return String'("('") /= "')";
         when others => return False;
      end case;
   end Is_Delimiter;

   function Next (Item : Some; Steps : Natural) return Some is
      Result : Some := Item;
   begin
      for Step in 1 .. Steps loop
         Result := Next (Result);
      end loop;
      return Result;
   end Next;

   function Next (Item : Some) return Some is
   begin
      if Item = Some'Last then
         return Quotes.Some'('A');
      end if;
      return Some'Succ (Item);
   end Next;

   function First return Some is
   begin
      return Some'('A');
   end First;

   procedure Reset (Item : out some) is
   begin
      Item := some'('B');
   end Reset;

   function Both return Pair is
   begin
      return Pair'(Some'('A'), Some
        '('B'));
   end Both;

   function Image (Item : Some) return String is
      Mark : constant Character := Character'('"');
   begin
      return Mark & Some'Image (Item) & Character'('"') & "";
   end Image;

end Quotes;
